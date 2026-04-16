#!/usr/bin/env bash
set -euo pipefail

RUN_ID=2
FUEL_CODE="GASOIL"
CSV_IN_CONTAINER="/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"

sudo docker compose exec -T web sh -lc "python manage.py shell <<'PY'
import csv, re
from er_pricing.models import RoutePricingInput, FuelProduct

RUN_ID = $RUN_ID
FUEL_CODE = '$FUEL_CODE'
CSV_PATH = '$CSV_IN_CONTAINER'

def norm(s):
    if s is None:
        return ''
    s = str(s).strip()
    s = re.sub(r'\\s+', ' ', s)
    return s.upper()

def norm_compact(s):
    s = norm(s)
    s = s.replace(' ', '')
    s = s.replace('–','-').replace('—','-')
    return s

IGNORE_ROUTE_SUB = {
    '', 'NONE', 'N/A',
    'ALLROAD', 'ALL-ROAD', 'ALL_ROAD',
    'ROAD', 'RAIL', 'DIRECT',
}

# 1) Build set of (supplier, route_name) that should be ACTIVE
in_use = set()
bad_rows = 0

with open(CSV_PATH, newline='') as f:
    r = csv.DictReader(f)
    for row in r:
        if norm(row.get('fuel_code')) != FUEL_CODE:
            continue

        sup = norm_compact(row.get('supplier', ''))
        rm  = norm_compact(row.get('route_main', ''))
        rs  = norm_compact(row.get('route_sub', ''))

        if not sup or not rm:
            bad_rows += 1
            continue

        # route_sub is sometimes NOT part of the route_name (e.g. 'all road')
        route = rm
        if rs and (rs not in IGNORE_ROUTE_SUB) and (not rs.startswith('|')):
            route = rm + rs

        # normalize common truncation
        if route == 'DAR-LL':
            route = 'DAR-LLW'

        in_use.add((sup, route))

print('CSV fuel rows matched:', len(in_use), 'unique supplier+route pairs; skipped_bad_rows:', bad_rows)
print('CSV sample (first 10):')
for i, x in enumerate(sorted(in_use)[:10], 1):
    print(' ', i, '|', x[0], '|', x[1])

fuel = FuelProduct.objects.get(code=FUEL_CODE)
qs = RoutePricingInput.objects.select_related('route','route__supplier').filter(run_id=RUN_ID, fuel=fuel)

total = qs.count()

# 2) Debug: show why matching fails (first 15 rows)
print('\\nDB sample (first 15):')
db_sample = list(qs[:15])
for inp in db_sample:
    sup_db = norm_compact(inp.route.supplier.name)
    route_db = norm_compact(inp.route.route_name)
    print(' inp_id=', inp.id, '|', sup_db, '|', route_db, '| in_csv=', (sup_db, route_db) in in_use)

# 3) Apply activation
changed = 0
active = 0
inactive = 0

for inp in qs:
    sup_db = norm_compact(inp.route.supplier.name)
    route_db = norm_compact(inp.route.route_name)
    should_be_active = (sup_db, route_db) in in_use

    if inp.is_active != should_be_active:
        inp.is_active = should_be_active
        inp.save(update_fields=['is_active'])
        changed += 1

    if should_be_active:
        active += 1
    else:
        inactive += 1

print('\\nRUN', RUN_ID, 'FUEL', FUEL_CODE)
print('Total rows:', total)
print('Now active:', active)
print('Now inactive:', inactive)
print('Changed rows:', changed)
PY"
