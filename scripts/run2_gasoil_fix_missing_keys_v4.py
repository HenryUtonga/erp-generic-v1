# /opt/workflow/run2_gasoil_fix_missing_keys_v4.py
# Fix missing GASOIL routes for RUN 2 by:
#  - mapping CSV supplier+route to existing DB routes (changing supplier on the correct route)
#  - ensuring SubPort exists WITH a valid Port FK (SubPort.port is NOT NULL)
#  - then activating exactly the CSV routes (20 in-use) and deactivating the rest (40 total)

import csv
import re
from collections import defaultdict

from er_pricing.models import RoutePricingInput, Supplier, SubPort

RUN_ID = 2
FUEL_CODE = "GASOIL"
CSV_PATH = "/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"

IGNORE_ROUTE_SUB = {
    "", "NONE", "N/A",
    "ALLROAD", "ALL-ROAD", "ALL_ROAD", "ALL ROAD",
    "ALLRAIL", "ALL-RAIL", "ALL_RAIL", "ALL RAIL",
    "ROAD", "RAIL", "DIRECT",
    "NORMAL", "NOCMA",
}

def compact(s: str) -> str:
    s = (s or "").strip().upper()
    s = re.sub(r"\s+", "", s)
    return re.sub(r"[^A-Z0-9]", "", s)

def norm_supplier_raw(name: str) -> str:
    s = (name or "").strip()
    return s

def norm_supplier_key(name: str) -> str:
    # normalize common variations to improve matching
    s = compact(name)
    s = s.replace("AUGUSTANOCMA", "AUGUSTA")
    s = s.replace("LAKEOILNOCMA", "LAKEOIL")
    s = s.replace("OILCOMDAR", "OILCOM-DAR".replace("-", ""))
    s = s.replace("OILCOMMCCL", "OILCOM-MCCL".replace("-", ""))
    s = s.replace("OILCOMMCCLMBEYA", "OILCOM-MCCLMBEYA".replace("-", ""))
    return s

def norm_route_key(route_name: str) -> str:
    # e.g. "DAR-LLW" -> "DARLLW"
    return compact(route_name)

def subport_key_from_csv(route_sub: str) -> str:
    rs = (route_sub or "").strip().upper()
    if rs in IGNORE_ROUTE_SUB:
        return ""
    return compact(rs)

def subport_key_from_db(route) -> str:
    sp = getattr(route, "subport", None)
    if not sp:
        return ""
    # SubPort may have name or code; be defensive
    if hasattr(sp, "code"):
        return compact(getattr(sp, "code") or "")
    return compact(getattr(sp, "name") or "")

def ensure_subport_for_route(route, sub_key: str):
    """
    Create/get SubPort with NOT NULL port FK.
    We attach the subport to the same Port as the route.port
    (this satisfies the DB constraint and is consistent within this schema).
    """
    if not sub_key:
        return None

    port = getattr(route, "port", None)
    if port is None:
        # If the route has no port, we can't create a valid SubPort (port_id NOT NULL)
        return None

    # SubPort likely has fields: name, port
    # Use name=sub_key, port=route.port
    obj = SubPort.objects.filter(port=port, name=sub_key).first()
    if obj:
        return obj

    obj = SubPort.objects.create(port=port, name=sub_key)
    return obj

def read_csv_desired_keys():
    desired = set()
    desired_raw = []  # keep raw values for better supplier creation later

    with open(CSV_PATH, newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            if compact(row.get("fuel_code")) != FUEL_CODE:
                continue

            sup_raw = norm_supplier_raw(row.get("supplier", ""))
            rm_raw  = (row.get("route_main", "") or "").strip()
            rs_raw  = (row.get("route_sub", "") or "").strip()

            sup_k = norm_supplier_key(sup_raw)
            rm_k  = norm_route_key(rm_raw)
            sp_k  = subport_key_from_csv(rs_raw)

            if not sup_k or not rm_k:
                continue

            desired.add((sup_k, rm_k, sp_k))
            desired_raw.append((sup_raw.strip(), sup_k, rm_raw.strip(), rm_k, sp_k))

    return desired, desired_raw

def build_db_index(qs):
    """
    Build indexes to find a candidate RoutePricingInput by route_main + subport.
    """
    by_route_sub = defaultdict(list)  # (rm_k, sp_k) -> [inp]
    by_route_anysub = defaultdict(list)  # rm_k -> [inp]

    for inp in qs:
        r = inp.route
        sup_k = norm_supplier_key(r.supplier.name if r.supplier else "")
        rm_k  = norm_route_key(r.route_name)
        sp_k  = subport_key_from_db(r)
        by_route_sub[(rm_k, sp_k)].append(inp)
        by_route_anysub[rm_k].append(inp)

    return by_route_sub, by_route_anysub

def main():
    print(f"Reading CSV: {CSV_PATH}")
    desired_keys, desired_raw = read_csv_desired_keys()
    print("CSV desired unique keys:", len(desired_keys))

    qs = (
        RoutePricingInput.objects
        .filter(run_id=RUN_ID, route__fuel__code=FUEL_CODE)
        .select_related("route__fuel", "route__supplier", "route__port", "route__subport")
        .order_by("id")
    )
    print(f"DB total rows (run={RUN_ID}, fuel={FUEL_CODE}):", qs.count())

    by_route_sub, by_route_anysub = build_db_index(qs)

    # compute missing
    db_keys = set()
    for inp in qs:
        r = inp.route
        db_keys.add((norm_supplier_key(r.supplier.name if r.supplier else ""), norm_route_key(r.route_name), subport_key_from_db(r)))

    missing = sorted(list(desired_keys - db_keys))
    print("CSV keys missing in DB before fixes:", len(missing))
    if missing:
        print("MISSING sample (up to 20):")
        for x in missing[:20]:
            print(" ", x)

    supplier_changes = 0
    subport_changes = 0
    created_suppliers = 0
    created_subports = 0
    touched_routes = set()

    # Try to fix by re-assigning supplier on the correct route_name (+subport if provided)
    for (sup_k, rm_k, sp_k) in missing:
        candidates = []
        # Prefer exact subport match
        if sp_k != "":
            candidates = by_route_sub.get((rm_k, sp_k), [])
        # If none, fall back to any route with same route_main (ignore subport)
        if not candidates:
            candidates = by_route_anysub.get(rm_k, [])

        if not candidates:
            continue

        inp = candidates[0]
        route = inp.route

        # ensure supplier exists with a reasonable display name
        # choose a raw supplier name from CSV that matches sup_k if possible
        raw_name = None
        for (sup_raw, sup_key2, rm_raw, rm_key2, sp_key2) in desired_raw:
            if sup_key2 == sup_k:
                raw_name = sup_raw
                break
        if not raw_name:
            raw_name = sup_k  # fallback

        sup_obj = Supplier.objects.filter(name__iexact=raw_name).first()
        if not sup_obj:
            sup_obj = Supplier.objects.filter(name__icontains=raw_name).first()
        if not sup_obj:
            sup_obj = Supplier.objects.create(name=raw_name)
            created_suppliers += 1

        if route.supplier_id != sup_obj.id:
            route.supplier = sup_obj
            route.save(update_fields=["supplier"])
            supplier_changes += 1
            touched_routes.add(route.id)

        # if CSV expects a subport, ensure it exists and set it
        if sp_k != "":
            existing_sp = subport_key_from_db(route)
            if existing_sp != sp_k:
                sp_obj = SubPort.objects.filter(port=route.port, name=sp_k).first()
                if not sp_obj:
                    sp_obj = ensure_subport_for_route(route, sp_k)
                    if sp_obj:
                        created_subports += 1
                if sp_obj and getattr(route, "subport_id", None) != sp_obj.id:
                    route.subport = sp_obj
                    route.save(update_fields=["subport"])
                    subport_changes += 1
                    touched_routes.add(route.id)

    # Recompute keys after fixes
    qs2 = (
        RoutePricingInput.objects
        .filter(run_id=RUN_ID, route__fuel__code=FUEL_CODE)
        .select_related("route__supplier", "route__port", "route__subport")
    )
    db_keys2 = set()
    for inp in qs2:
        r = inp.route
        db_keys2.add((norm_supplier_key(r.supplier.name if r.supplier else ""), norm_route_key(r.route_name), subport_key_from_db(r)))

    still_missing = sorted(list(desired_keys - db_keys2))
    print("Supplier changes applied:", supplier_changes, "SubPort changes applied:", subport_changes)
    print("Created suppliers:", created_suppliers, "Created subports:", created_subports)
    print("CSV keys missing in DB after fixes:", len(still_missing))
    if still_missing:
        print("STILL_MISSING sample (up to 20):")
        for x in still_missing[:20]:
            print(" ", x)
        print("\nSTOP: Not activating because some CSV keys still do not exist in DB.")
        print("Fix those remaining routes/suppliers manually (or extend mapping), then rerun this script.")
        return

    # Activate exactly the CSV routes:
    # First, deactivate all
    qs2.update(is_active=False)

    # Then activate matching ones.
    # If CSV subport key is "", match ANY subport for that supplier+route_main.
    desired_anysub = set((sup, rm) for (sup, rm, sp) in desired_keys if sp == "")
    desired_exact  = set((sup, rm, sp) for (sup, rm, sp) in desired_keys if sp != "")

    activated = 0
    for inp in qs2:
        r = inp.route
        sup = norm_supplier_key(r.supplier.name if r.supplier else "")
        rm  = norm_route_key(r.route_name)
        sp  = subport_key_from_db(r)
        ok = False
        if (sup, rm) in desired_anysub:
            ok = True
        if (sup, rm, sp) in desired_exact:
            ok = True
        if ok:
            inp.is_active = True
            inp.save(update_fields=["is_active"])
            activated += 1

    total = qs2.count()
    active = RoutePricingInput.objects.filter(run_id=RUN_ID, route__fuel__code=FUEL_CODE, is_active=True).count()
    inactive = total - active
    print(f"\nRESULT (run={RUN_ID}, fuel={FUEL_CODE})")
    print("Now active:", active)
    print("Now inactive:", inactive)
    print("Activated rows written:", activated)
    print("DONE")

main()
