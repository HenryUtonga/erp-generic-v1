# /opt/workflow/run2_gasoil_fix_routes_and_activate.py
#
# Purpose:
# 1) Read the normalized CSV in the container:
#       /tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv
# 2) Ensure DB suppliers/routes exist and match CSV naming (fix supplier assignments where needed)
# 3) Activate exactly the 20 GASOIL routes from CSV for RUN_ID=2, deactivate the rest
#
# NOTE:
# - This script is meant to be executed INSIDE Django context via:
#       python manage.py shell < /tmp/run2_gasoil_fix_routes_and_activate.py
#
import csv
from collections import defaultdict

from django.db import transaction
from er_pricing.models import (
    PricingRun,
    FuelProduct,
    Supplier,
    Route,
    RoutePricingInput,
)

RUN_ID = 2
FUEL_CODE = "GASOIL"
CSV_PATH = "/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"

# ----------------------------
# Normalization helpers
# ----------------------------
def compact(s: str) -> str:
    s = (s or "").strip().upper()
    # remove spaces, slashes, dashes, underscores for matching keys
    for ch in [" ", "/", "-", "_"]:
        s = s.replace(ch, "")
    return s

def norm_supplier_name(raw: str) -> str:
    s = (raw or "").strip()
    # match known suffix patterns
    up = compact(s)
    # treat AUGUSTA-NOCMA etc as AUGUSTA
    if "AUGUSTA" in up:
        return "Augusta"
    if "LAKEOIL" in up:
        return "LakeOil"
    if up in ("TOTSA",):
        return "Totsa"
    if up in ("ALFA",):
        return "Alfa"
    if up in ("CHPKLLW", "CHPK-LLW", "CHPK/LLW"):
        return "Chpk-LLW"
    if up == "OILCOMMCCLMBEYA":
        return "Oilcom-MCCL MBEYA"
    if up == "OILCOMMCCL":
        return "Oilcom-MCCL"
    if up == "OILCOMDAR":
        return "Oilcom-DAR"
    if up == "GLENCORE":
        return "Glencore"
    if up == "CAMEL":
        return "Camel"
    # default: keep original trimmed
    return s.strip() if s.strip() else raw

def norm_route_name(route_main: str) -> str:
    # We match DB route_name primarily (e.g., BEI-BT, BEI-LLW, DAR-LLW, DAR-MZUZU, etc.)
    rm = (route_main or "").strip()
    # common tidy
    rm = rm.replace("–", "-").replace("—", "-")
    rm = " ".join(rm.split())
    return rm

def pick_subport(route_sub: str):
    # If route_sub is something like NOCMA / NORMAL / etc, we use it to match Route.subport (if you have it).
    # But most of your Route identity is route_name+supplier+fuel; subport often not populated.
    rs = (route_sub or "").strip()
    if not rs:
        return None
    up = compact(rs)
    # ignore generic labels that shouldn't affect identity
    IGNORE = {
        "", "NONE", "NA", "N/A",
        "ALLROAD", "ALL-ROAD", "ALL_ROAD",
        "ALLRAIL", "ALL-RAIL", "ALL_RAIL",
        "ROAD", "RAIL", "DIRECT",
    }
    if up in IGNORE:
        return None
    # treat NOCMA / NORMAL as subport labels
    return rs

# ----------------------------
# Load CSV: build desired in-use route keys
# ----------------------------
desired = set()
desired_raw = []  # keep for reporting

with open(CSV_PATH, newline="") as f:
    reader = csv.DictReader(f)
    for row in reader:
        if compact(row.get("fuel_code")) != compact(FUEL_CODE):
            continue
        sup = norm_supplier_name(row.get("supplier", ""))
        rm = norm_route_name(row.get("route_main", ""))
        rs = row.get("route_sub", "")
        subp = pick_subport(rs)

        if not sup or not rm:
            continue

        key = (compact(sup), compact(rm), compact(subp) if subp else "")
        desired.add(key)
        desired_raw.append((sup, rm, subp))

print("Reading CSV:", CSV_PATH)
print("CSV desired unique keys:", len(desired))

# ----------------------------
# DB: load run + fuel
# ----------------------------
run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

# All inputs for run+fuel (40 rows expected)
inputs = list(
    RoutePricingInput.objects.filter(run=run, fuel=fuel)
    .select_related("route__supplier", "route")
    .order_by("id")
)

print(f"DB total rows (run={RUN_ID}, fuel={FUEL_CODE}):", len(inputs))

# Build DB key -> list of RoutePricingInput
db_map = defaultdict(list)
for inp in inputs:
    r = inp.route
    sup = r.supplier.name if r.supplier else ""
    rm = r.route_name or ""
    subp = (r.subport or "") if hasattr(r, "subport") else ""
    key = (compact(sup), compact(rm), compact(subp))
    db_map[key].append(inp)

# ----------------------------
# Attempt automatic fixes for common mismatches
# (Supplier exists but route row has UNKNOWN or variant supplier)
# ----------------------------
def ensure_supplier(name: str) -> Supplier:
    obj, _ = Supplier.objects.get_or_create(name=name)
    return obj

# For each desired key missing in DB, try:
# 1) match by route_name+fuel only, then adjust supplier if that route currently UNKNOWN
# 2) match by supplier+fuel only, then adjust route_name (rare)
missing = []
for key in sorted(desired):
    if key not in db_map:
        missing.append(key)

print("CSV keys missing in DB before fixes:", len(missing))

changed_supplier = 0

with transaction.atomic():
    for (sup_k, rm_k, subp_k) in missing:
        # recover pretty strings from compact forms (best effort)
        # We'll search using route_name contains patterns rather than rebuilding exact formatting.
        sup_guess = None
        rm_guess = None

        # Use desired_raw to find first matching compact pair to recover original casing
        for (sup, rm, subp) in desired_raw:
            if compact(sup) == sup_k and compact(rm) == rm_k and (compact(subp) if subp else "") == subp_k:
                sup_guess = sup
                rm_guess = rm
                break
        if not sup_guess:
            continue
        if not rm_guess:
            continue

        # Find any Route for this fuel with matching route_name (case-insensitive-ish)
        cand_routes = Route.objects.filter(fuel=fuel, route_name__iexact=rm_guess).select_related("supplier")
        if not cand_routes.exists():
            # loosen: contains
            cand_routes = Route.objects.filter(fuel=fuel, route_name__icontains=rm_guess.split("-")[0]).select_related("supplier")

        # If we found a candidate route but supplier is UNKNOWN, flip supplier to desired supplier
        target_supplier = ensure_supplier(sup_guess)

        for r in cand_routes:
            if r.supplier and compact(r.supplier.name) in ("UNKNOWN", ""):
                # But only if this route is part of this RUN (has RoutePricingInput)
                inp = RoutePricingInput.objects.filter(run=run, fuel=fuel, route=r).first()
                if inp:
                    r.supplier = target_supplier
                    r.save(update_fields=["supplier"])
                    changed_supplier += 1

        # refresh db_map after potential changes (simple approach: rebuild for affected fuel+run)
    # end transaction

# Rebuild db_map after fix attempts
inputs = list(
    RoutePricingInput.objects.filter(run=run, fuel=fuel)
    .select_related("route__supplier", "route")
    .order_by("id")
)
db_map = defaultdict(list)
for inp in inputs:
    r = inp.route
    sup = r.supplier.name if r.supplier else ""
    rm = r.route_name or ""
    subp = (r.subport or "") if hasattr(r, "subport") else ""
    key = (compact(sup), compact(rm), compact(subp))
    db_map[key].append(inp)

still_missing = [k for k in desired if k not in db_map]
print("Supplier fixes applied:", changed_supplier)
print("CSV keys missing in DB after fixes:", len(still_missing))
if still_missing:
    print("STILL_MISSING sample (up to 20):")
    for k in sorted(still_missing)[:20]:
        print(" ", k)

# ----------------------------
# Activate/deactivate exactly per CSV (only if we can match all 20)
# ----------------------------
if still_missing:
    print("\nSTOP: Not activating because some CSV keys still do not exist in DB.")
    print("Fix those routes/suppliers first, then rerun this script.")
else:
    changed = 0
    active_now = 0
    inactive_now = 0

    with transaction.atomic():
        for inp in inputs:
            r = inp.route
            sup = r.supplier.name if r.supplier else ""
            rm = r.route_name or ""
            subp = (r.subport or "") if hasattr(r, "subport") else ""
            key = (compact(sup), compact(rm), compact(subp))

            should_be_active = key in desired
            if r.active != should_be_active:
                r.active = should_be_active
                r.save(update_fields=["active"])
                changed += 1

            if r.active:
                active_now += 1
            else:
                inactive_now += 1

    print("\nRESULT (run=2, fuel=GASOIL)")
    print("Total rows:", len(inputs))
    print("Now active:", active_now)
    print("Now inactive:", inactive_now)
    print("Changed rows:", changed)
    print("OK: Active rows match CSV exactly.")
