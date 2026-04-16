#!/usr/bin/env bash
set -e

RUN_ID=2
FUEL_CODE="GASOIL"
CSV_IN_CONTAINER="/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"

sudo docker compose exec -T web sh -lc "python manage.py shell -c '
import csv, re
from er_pricing.models import RoutePricingInput, FuelProduct

RUN_ID = int(\"$RUN_ID\")
FUEL_CODE = \"$FUEL_CODE\"
CSV_PATH = \"$CSV_IN_CONTAINER\"

def norm(s):
    if s is None:
        return \"\"
    s = str(s).strip()
    s = re.sub(r\"\\s+\", \" \", s)
    return s.upper()

def norm_compact(s):
    s = norm(s)
    # remove spaces for matching like \"Dar-\" + \"Mzuzu\" -> \"DAR-MZUZU\"
    s = s.replace(\" \", \"\")
    # common cleanup
    s = s.replace(\"–\", \"-\").replace(\"—\", \"-\")
    s = s.replace(\"/\", \"/\")
    return s

# 1) Read CSV and build in-use keys (supplier + route string)
in_use = set()
missing_rows = 0

with open(CSV_PATH, newline=\"\") as f:
    r = csv.DictReader(f)
    for row in r:
        # only this fuel
        if norm(row.get(\"fuel_code\")) != FUEL_CODE:
            continue

        sup = norm_compact(row.get(\"supplier\", \"\"))
        rm  = norm_compact(row.get(\"route_main\", \"\"))
        rs  = norm_compact(row.get(\"route_sub\", \"\"))

        if not sup or not rm:
            missing_rows += 1
            continue

        # combine route parts
        route = rm + (rs if rs else \"\")
        # fix common truncations
        if route == \"DAR-LL\":
            route = \"DAR-LLW\"
        in_use.add((sup, route))

print(\"CSV fuel rows matched:\", len(in_use), \"unique supplier+route pairs; skipped_bad_rows:\", missing_rows)

fuel = FuelProduct.objects.get(code=FUEL_CODE)

qs = RoutePricingInput.objects.select_related(\"route\",\"route__supplier\").filter(run_id=RUN_ID, fuel=fuel)
total = qs.count()

changed = 0
activated = 0
deactivated = 0
unmatched_active = []

for inp in qs:
    sup_db = norm_compact(inp.route.supplier.name)
    route_db = norm_compact(inp.route.route_name)

    should_be_active = (sup_db, route_db) in in_use

    if inp.is_active != should_be_active:
        inp.is_active = should_be_active
        inp.save(update_fields=[\"is_active\"])
        changed += 1

    if inp.is_active:
        activated += 1
        if (sup_db, route_db) not in in_use:
            unmatched_active.append((inp.id, inp.route.excel_column, inp.route.route_name, inp.route.supplier.name))
    else:
        deactivated += 1

print(\"RUN\", RUN_ID, \"FUEL\", FUEL_CODE)
print(\"Total rows:\", total)
print(\"Now active:\", activated)
print(\"Now inactive:\", deactivated)
print(\"Changed rows:\", changed)

# show a small sample of anything active that is NOT in the CSV set (should be none)
if unmatched_active:
    print(\"WARNING: active rows not found in CSV (sample up to 15):\")
    for x in unmatched_active[:15]:
        print(\"  inp_id=\", x[0], \"col=\", x[1], \"route=\", x[2], \"supplier=\", x[3])
else:
    print(\"OK: All active rows are exactly those found in the CSV.\")
'"
"
