# /opt/workflow/run2_gasoil_debug_pairs.py
# Purpose:
# - Read negotiated CSV pairs (supplier + route) for GASOIL
# - Match them to Run 2 GASOIL RoutePricingInput rows
# - Set is_active=True only for matched pairs, and False for the rest
# - Print clear mismatch reports

import csv
import re
from collections import Counter

RUN_ID = 2
FUEL_CODE = "GASOIL"
CSV_PATH = "/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"

IGNORE_ROUTE_SUB = {
    "", "NONE", "N/A",
    "ALLROAD", "ALL-ROAD", "ALL_ROAD",
    "ROAD", "RAIL", "DIRECT",
}

def compact(s: str) -> str:
    s = (s or "").strip().upper()
    s = re.sub(r"\s+", "", s)
    return s

def norm_supplier(name: str) -> str:
    s = (name or "").strip().upper()
    s = re.sub(r"\s+", " ", s).strip()

    # normalize common suffix styles
    s = s.replace("AUGUSTA-NOCMA", "AUGUSTA")
    s = s.replace("AUGUSTA NOCMA", "AUGUSTA")
    s = s.replace("LAKEOIL-NOCMA", "LAKEOIL")
    s = s.replace("LAKEOIL NOCMA", "LAKEOIL")

    # normalize slashes/aliases spacing
    s = s.replace("IPG/TOTSA", "TOTSA")
    s = s.replace("IPG/ TOTSA", "TOTSA")
    s = s.replace("IPG / TOTSA", "TOTSA")
    s = s.replace("IPG/TOTSA", "TOTSA")

    return compact(s)

def norm_route(route_name: str) -> str:
    s = (route_name or "").strip().upper()

    # common expansions / synonyms
    s = s.replace("BEIRA", "BEI")
    s = s.replace("LILONGWE", "LLW")
    s = s.replace("MZUZU", "MZ")

    # remove spaces
    s = re.sub(r"\s+", "", s)

    # keep only letters/digits (remove '-', '/', etc.)
    s = re.sub(r"[^A-Z0-9]", "", s)

    # if it ends with "LL" treat as "LLW" (some DB routes are DAR-LL)
    if s.endswith("LL") and not s.endswith("LLW"):
        s = s[:-2] + "LLW"

    return s

def make_csv_key(supplier: str, route_main: str, route_sub: str) -> tuple[str, str]:
    sup = norm_supplier(supplier)
    rm  = norm_route(route_main)

    rs = compact(route_sub)
    if rs and rs not in IGNORE_ROUTE_SUB:
        # treat as sub-identity ONLY if it's not generic
        rm = rm + "_" + rs

    return (sup, rm)

def make_db_key(supplier_name: str, route_name: str) -> tuple[str, str]:
    return (norm_supplier(supplier_name), norm_route(route_name))

print(f"Reading CSV: {CSV_PATH}")

in_use = set()
bad_rows = 0
fuel_rows = 0
csv_pairs_counter = Counter()

with open(CSV_PATH, newline="") as f:
    r = csv.DictReader(f)
    for row in r:
        if compact(row.get("fuel_code")) != FUEL_CODE:
            continue
        fuel_rows += 1

        sup = row.get("supplier", "")
        rm  = row.get("route_main", "")
        rs  = row.get("route_sub", "")

        key = make_csv_key(sup, rm, rs)
        if not key[0] or not key[1]:
            bad_rows += 1
            continue

        in_use.add(key)
        csv_pairs_counter[key] += 1

print(f"CSV {FUEL_CODE} rows processed: {fuel_rows}")
print(f"CSV unique supplier+route pairs: {len(in_use)}")
print(f"CSV bad/empty rows skipped: {bad_rows}")

# --- Django work inside shell ---
from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

qs = RoutePricingInput.objects.select_related("route", "route__supplier").filter(run=run, fuel=fuel).order_by("id")

print(f"\nDB total rows (run={RUN_ID}, fuel={FUEL_CODE}): {qs.count()}")

db_keys = {}
dupe_db_keys = []
for inp in qs:
    k = make_db_key(inp.route.supplier.name, inp.route.route_name)
    if k in db_keys:
        dupe_db_keys.append((k, db_keys[k].id, inp.id))
    db_keys[k] = inp

if dupe_db_keys:
    print("\nWARNING: Duplicate DB supplier+route keys detected (first 10 shown):")
    for k, a, b in dupe_db_keys[:10]:
        print("  key=", k, "inp_id_a=", a, "inp_id_b=", b)

# Show some samples (helps you visually validate normalization)
print("\nCSV sample (first 15 unique keys):")
for i, k in enumerate(sorted(in_use)[:15], 1):
    print(f"  {i:>2} | {k[0]} | {k[1]} | count={csv_pairs_counter[k]}")

print("\nDB sample (first 15 rows):")
for i, inp in enumerate(qs[:15], 1):
    k = make_db_key(inp.route.supplier.name, inp.route.route_name)
    print(f"  {i:>2} | inp_id={inp.id} | {k[0]} | {k[1]} | is_active={inp.is_active}")

# Compute set differences
csv_not_in_db = sorted(list(in_use - set(db_keys.keys())))
db_not_in_csv = sorted(list(set(db_keys.keys()) - in_use))

print(f"\nCSV pairs NOT FOUND in DB: {len(csv_not_in_db)}")
for row in csv_not_in_db[:30]:
    print("  MISSING_IN_DB:", row)
if len(csv_not_in_db) > 30:
    print("  ... truncated ...")

print(f"\nDB pairs NOT IN CSV: {len(db_not_in_csv)} (these should become inactive)")
for row in db_not_in_csv[:30]:
    print("  NOT_IN_CSV:", row)
if len(db_not_in_csv) > 30:
    print("  ... truncated ...")

# Apply activation
changed = 0
active_after = 0
inactive_after = 0

for inp in qs:
    k = make_db_key(inp.route.supplier.name, inp.route.route_name)
    should_be_active = (k in in_use)

    if inp.is_active != should_be_active:
        inp.is_active = should_be_active
        inp.save(update_fields=["is_active"])
        changed += 1

    if inp.is_active:
        active_after += 1
    else:
        inactive_after += 1

print(f"\nRESULT (run={RUN_ID}, fuel={FUEL_CODE})")
print("Now active:", active_after)
print("Now inactive:", inactive_after)
print("Changed rows:", changed)

# Strong validation
active_keys = set(
    make_db_key(x.route.supplier.name, x.route.route_name)
    for x in qs.filter(is_active=True)
)
if active_keys == in_use:
    print("OK: Active rows match CSV exactly (after normalization).")
else:
    print("WARNING: Active rows do NOT match CSV exactly.")
    print("  active_not_in_csv =", len(active_keys - in_use))
    print("  csv_not_active    =", len(in_use - active_keys))
