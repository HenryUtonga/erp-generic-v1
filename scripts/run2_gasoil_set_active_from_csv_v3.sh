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

def compact(s):
    s = norm(s)
    s = s.replace(' ', '')
    s = s.replace('–','-').replace('—','-')
    s = s.replace('|','')   # excel sometimes has separators like "DAR-Chil- | Chpk-LLW"
    return s

# Treat these as NOT part of route identity
IGNORE_ROUTE_SUB = {
    '', 'NONE', 'N/A',
    'ALLROAD', 'ALL-ROAD', 'ALL_ROAD',
    'ROAD', 'RAIL', 'DIRECT',
}

# Supplier aliases (normalize known suffix styles)
def norm_supplier(name):
    s = compact(name)
    # common suffix variants that should match base supplier
    for suf in ['-NOCMA', '_NOCMA', 'NOCMA']:
        if s.endswith(suf.replace('-','')):
            pass
    # remove “-NOCMA” style suffix if present
    s = s.replace('AUGUSTA-NOCMA','AUGUSTA')
    s = s.replace('LAKEOIL-NOCMA','LAKEOIL')
    s = s.replace('AUGUSTA NOCMA','AUGUSTA')
    return s

# 1) Build in-use set from CSV as (supplier, route_main, subport)
in_use = set()
bad_rows = 0

with open(CSV_PATH, newline='') as f:
    r = csv.DictReader(f)
    for row in r:
        if compact(row.get('fuel_code')) != FUEL_CODE:
            continue

        sup = norm_supplier(row.get('supplier', ''))
        rm  = compact(row.get('route_main', ''))
        rs  = compact(row.get('route_sub', ''))

        if not sup or not rm:
            bad_rows += 1
            continue

        # route_sub: only treat as subport if it's not a generic label like "all road"
        sub = ''
        if rs and (rs not in IGNORE_ROUTE_SUB):
            sub = rs

        # normalize truncations/variants
        if rm == 'DAR-LL':
            rm = 'DAR-LLW'
        if rm == 'BEI-LL':
            # some sheets shorten LLW to LL
            rm = 'BEI-LLW'

        in_use.add((sup, rm, sub))

print('CSV fuel rows matched:', len(in_use), 'unique supplier+route+subport tuples; skipped_bad_rows:', bad_rows)
print('CSV sample (first 12):')
for i, x in enumerate(sorted(in_use)[:12], 1):
    print(' ', i, '|', x[0], '|', x[1], '| sub=', x[2])

fuel = FuelProduct.objects.get(code=FUEL_CODE)
qs = RoutePricingInput.objects.select_related('route','route__supplier').filter(run_id=RUN_ID, fuel=fuel)

total = qs.count()

# 2) Debug DB sample with (supplier, route_name, subport)
print('\\nDB sample (first 20):')
db_sample = list(qs[:20])
for inp in db_sample:
    sup_db = norm_supplier(inp.route.supplier.name)
    rm_db  = compact(inp.route.route_name)
    sub_db = compact(getattr(inp.route, 'subport', '') or '')
    hit = (sup_db, rm_db, sub_db) in in_use
    print(' inp_id=', inp.id, '|', sup_db, '|', rm_db, '| sub=', sub_db, '| in_csv=', hit)

# 3) Apply activation based on tuple match
changed = 0
active = 0
inactive = 0

for inp in qs:
    sup_db = norm_supplier(inp.route.supplier.name)
    rm_db  = compact(inp.route.route_name)
    sub_db = compact(getattr(inp.route, 'subport', '') or '')

    should_be_active = (sup_db, rm_db, sub_db) in in_use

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

# 4) Show first 30 misses to help fix remaining naming issues
misses = []
for inp in qs:
    sup_db = norm_supplier(inp.route.supplier.name)
    rm_db  = compact(inp.route.route_name)
    sub_db = compact(getattr(inp.route, 'subport', '') or '')
    if (sup_db, rm_db, sub_db) not in in_use:
        misses.append((inp.id, sup_db, rm_db, sub_db))
print('\\nDB misses (first 30):')
for m in misses[:30]:
    print(' ', m)
PY"
