import csv
from collections import defaultdict

from django.db import transaction
from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput, Supplier

# Ports/Subports model name may differ; we try common ones safely.
PORT_MODEL_CANDIDATES = [
    ("er_pricing", "Port"),
    ("er_pricing", "Depot"),   # fallback if you named it differently (unlikely)
]

CSV_PATH = "/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"
RUN_ID = 2
FUEL_CODE = "GASOIL"

def compact(s: str) -> str:
    s = "" if s is None else str(s)
    return "".join(ch for ch in s.upper().strip() if ch.isalnum())

IGNORE_ROUTE_SUB = {
    "", "NONE", "NA", "N/A",
    "ALLROAD", "ALL-ROAD", "ALL_ROAD",
    "ROAD", "RAIL", "DIRECT", "NORMAL"
}

def norm_supplier(name: str) -> str:
    s = compact(name)
    # normalize common suffix variants
    s = s.replace("AUGUSTANOCMA", "AUGUSTA")
    s = s.replace("AUGUSTA-NOCMA".replace("-", ""), "AUGUSTA")
    s = s.replace("LAKEOILNOCMA", "LAKEOIL")
    s = s.replace("LAKEOIL-NOCMA".replace("-", ""), "LAKEOIL")
    s = s.replace("OILCOM-DAR".replace("-", ""), "OILCOMDAR")
    s = s.replace("OILCOM-DAR", "OILCOMDAR")
    s = s.replace("OILCOMDAR", "OILCOMDAR")
    # TOTSA variants
    s = s.replace("TOTSA", "TOTSA")
    return s

def norm_route_main(rm: str) -> str:
    # keep only alnum, but preserve meaning
    return compact(rm)

def norm_subport(rs: str) -> str:
    rs0 = compact(rs)
    if rs0 in IGNORE_ROUTE_SUB:
        return ""
    # treat as meaningful subport
    return rs0

def get_port_model():
    # Dynamically import whatever your "port/subport" model is called (if any)
    from django.apps import apps
    for app_label, model_name in PORT_MODEL_CANDIDATES:
        try:
            return apps.get_model(app_label, model_name)
        except Exception:
            continue
    return None

PortModel = get_port_model()

def find_or_create_supplier(name: str) -> Supplier:
    # store as nicely cased in DB
    pretty = name.strip()
    obj, _ = Supplier.objects.get_or_create(name=pretty)
    return obj

def ensure_subport_obj(code_like: str):
    """
    Returns a Port/Subport object if your schema supports it.
    If no Port model exists, returns None and we simply don't set subport.
    """
    if not PortModel:
        return None

    raw = code_like.strip()
    if not raw:
        return None

    # Try common field names: code, name
    for field in ("code", "name"):
        try:
            q = {f"{field}__iexact": raw}
            obj = PortModel.objects.filter(**q).first()
            if obj:
                return obj
        except Exception:
            pass

    # Create if possible (best-effort)
    try:
        kwargs = {}
        if hasattr(PortModel, "code"):
            kwargs["code"] = raw.upper()
        if hasattr(PortModel, "name"):
            kwargs["name"] = raw.upper()
        obj = PortModel.objects.create(**kwargs)
        return obj
    except Exception:
        return None

def build_csv_keys():
    keys = set()
    counts = defaultdict(int)

    with open(CSV_PATH, newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            if compact(row.get("fuel_code")) != FUEL_CODE:
                continue
            sup = norm_supplier(row.get("supplier", ""))
            rm = norm_route_main(row.get("route_main", ""))
            rs = norm_subport(row.get("route_sub", ""))
            if not sup or not rm:
                continue
            key = (sup, rm, rs)
            keys.add(key)
            counts[key] += 1

    print("Reading CSV:", CSV_PATH)
    print("CSV desired unique keys:", len(keys))
    return keys, counts

def build_db_keys(run, fuel):
    db = []
    for inp in RoutePricingInput.objects.filter(run=run, fuel=fuel).select_related("route__supplier", "route"):
        r = inp.route
        sup = norm_supplier(r.supplier.name if r.supplier else "")
        rm = norm_route_main(r.route_name)
        # subport may be FK; normalize to its code/name/str
        rs_val = ""
        if getattr(r, "subport", None):
            rs_val = compact(getattr(r.subport, "code", "") or getattr(r.subport, "name", "") or str(r.subport))
        key = (sup, rm, rs_val)
        db.append((inp.id, inp, key))
    return db

def missing_keys(csv_keys, db_items):
    present = set(k for (_, _, k) in db_items)
    return sorted(list(csv_keys - present))

@transaction.atomic
def apply_fixes(run, fuel, csv_keys):
    """
    Fixes for the still-missing keys observed:
      - CHPKLLW / DAR-CHIL-CHPK-LLW / subport CHPKLLW
      - LAKEOIL / DAR-LLW / subport LLW
      - LAKEOIL / DAR-MZUZU / subport MZUZU
      - OILCOM(DAR/MCCL/MCCLMBEYA) / DAR-MZUZU / subport MZUZU
      - TOTSA / BEI-BT / subport ''
    """
    fixes = 0

    # Ensure suppliers exist (by pretty names)
    sup_map_pretty = {
        "ALFA": "Alfa",
        "CHPKLLW": "Chpk-LLW",
        "LAKEOIL": "LakeOil",
        "OILCOMDAR": "Oilcom-DAR",
        "OILCOMMCCL": "Oilcom-MCCL",
        "OILCOMMCCLMBEYA": "Oilcom-MCCL MBEYA",
        "TOTSA": "Totsa",
    }
    sup_objs = {}
    for k, pretty in sup_map_pretty.items():
        sup_objs[k] = find_or_create_supplier(pretty)

    # Subports we expect
    sp_llw = ensure_subport_obj("LLW")
    sp_mz = ensure_subport_obj("MZUZU")
    sp_chpk = ensure_subport_obj("CHPK-LLW")

    # Helper to set supplier/subport on matching routes within this fuel
    def fix_routes(route_name_contains=None, route_name_exact=None, supplier_from_contains=None,
                   supplier_to_key=None, subport_obj=None):
        nonlocal fixes
        qs = fuel.routes.all().select_related("supplier")
        if route_name_contains:
            qs = qs.filter(route_name__icontains=route_name_contains)
        if route_name_exact:
            qs = qs.filter(route_name__iexact=route_name_exact)
        if supplier_from_contains:
            qs = qs.filter(supplier__name__icontains=supplier_from_contains)

        for r in qs:
            changed = False
            if supplier_to_key:
                if r.supplier_id != sup_objs[supplier_to_key].id:
                    r.supplier = sup_objs[supplier_to_key]
                    changed = True
            if subport_obj is not None and hasattr(r, "subport"):
                # only set if empty
                if r.subport_id is None:
                    r.subport = subport_obj
                    changed = True
            if changed:
                r.save()
                fixes += 1

    # 1) CHPKLLW: the "DAR-CHIL..." route often exists but supplier is UNKNOWN/BPSA etc.
    # We try to catch any route containing "DAR-CHIL"
    fix_routes(route_name_contains="DAR-CHIL", supplier_from_contains="UNKNOWN", supplier_to_key="CHPKLLW", subport_obj=sp_chpk)
    fix_routes(route_name_contains="DAR-CHIL", supplier_from_contains="BPSA", supplier_to_key="CHPKLLW", subport_obj=sp_chpk)

    # 2) LakeOil DAR-LLW should have subport LLW
    fix_routes(route_name_contains="DAR-LLW", supplier_from_contains="LakeOil", supplier_to_key="LAKEOIL", subport_obj=sp_llw)

    # 3) LakeOil DAR-MZUZU should have subport MZUZU
    fix_routes(route_name_contains="DAR-MZ", supplier_from_contains="LakeOil", supplier_to_key="LAKEOIL", subport_obj=sp_mz)
    fix_routes(route_name_contains="DAR-MZUZU", supplier_from_contains="LakeOil", supplier_to_key="LAKEOIL", subport_obj=sp_mz)

    # 4) Oilcom suppliers for DAR-MZUZU should have subport MZUZU
    fix_routes(route_name_contains="DAR-MZ", supplier_from_contains="Oilcom-DAR", supplier_to_key="OILCOMDAR", subport_obj=sp_mz)
    fix_routes(route_name_contains="DAR-MZ", supplier_from_contains="Oilcom-MCCL", supplier_to_key="OILCOMMCCL", subport_obj=sp_mz)
    fix_routes(route_name_contains="DAR-MZ", supplier_from_contains="MBEYA", supplier_to_key="OILCOMMCCLMBEYA", subport_obj=sp_mz)

    # 5) TOTSA BEI-BT: sometimes stored under UNKNOWN/IPG*
    fix_routes(route_name_contains="BEI-BT", supplier_from_contains="UNKNOWN", supplier_to_key="TOTSA", subport_obj=None)
    fix_routes(route_name_contains="BEI-BT", supplier_from_contains="IPG", supplier_to_key="TOTSA", subport_obj=None)
    fix_routes(route_name_contains="BEI-Bt", supplier_from_contains="IPG", supplier_to_key="TOTSA", subport_obj=None)

    return fixes

def activate_exact(run, fuel, csv_keys):
    changed = 0
    qs = RoutePricingInput.objects.filter(run=run, fuel=fuel).select_related("route__supplier", "route")
    for inp in qs:
        r = inp.route
        sup = norm_supplier(r.supplier.name if r.supplier else "")
        rm = norm_route_main(r.route_name)
        rs = ""
        if getattr(r, "subport", None):
            rs = compact(getattr(r.subport, "code", "") or getattr(r.subport, "name", "") or str(r.subport))
        key = (sup, rm, rs)
        want_active = key in csv_keys
        if inp.is_active != want_active:
            inp.is_active = want_active
            inp.save(update_fields=["is_active"])
            changed += 1

    total = qs.count()
    active = qs.filter(is_active=True).count()
    inactive = total - active
    print(f"RUN {run.id} FUEL {fuel.code}")
    print("Total rows:", total)
    print("Now active:", active)
    print("Now inactive:", inactive)
    print("Changed rows:", changed)

def main():
    run = PricingRun.objects.get(id=RUN_ID)
    fuel = FuelProduct.objects.get(code=FUEL_CODE)

    csv_keys, csv_counts = build_csv_keys()
    db_items = build_db_keys(run, fuel)

    miss = missing_keys(csv_keys, db_items)
    print("DB total rows (run=2, fuel=GASOIL):", len(db_items))
    print("CSV keys missing in DB before fixes:", len(miss))
    if miss:
        print("MISSING sample (up to 20):")
        for x in miss[:20]:
            print(" ", x)

    fixes = apply_fixes(run, fuel, csv_keys)
    print("Route fixes applied:", fixes)

    db_items2 = build_db_keys(run, fuel)
    miss2 = missing_keys(csv_keys, db_items2)
    print("CSV keys missing in DB after fixes:", len(miss2))
    if miss2:
        print("STILL_MISSING sample (up to 20):")
        for x in miss2[:20]:
            print(" ", x)
        print("\nSTOP: Not activating because some CSV keys still do not exist in DB.")
        print("Fix those routes/suppliers/subports, then rerun this script.")
        return

    activate_exact(run, fuel, csv_keys)
    print("OK: Active rows now match CSV keys exactly.")

main()
