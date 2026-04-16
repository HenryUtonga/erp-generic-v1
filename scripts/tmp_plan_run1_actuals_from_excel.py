from decimal import Decimal, InvalidOperation
import re
import openpyxl

from er_pricing.models import PricingRun, FuelProduct, Route, RoutePricingResult

RUN_ID = 1
XLSX_PATH = '/data/er_pricing/Data to use.xlsx'
TARGET_ROUTE_COL = 'AA'

LABEL_TO_FIELD = {
    'FOB': 'fob_tpl',
    'RAILAGE': 'rail_tpl',
    'ROAD FREIGHT': 'road_tpl',
    'CLEARING AND HANDLING CHARGES': 'clearing_handling_tpl',
    'BROKERS COMMISSION': 'broker_commission_tpl',
    'GIT INSURANCE': 'git_ins_tpl',
    'LOSSES': 'storage_loss_tpl',
    'IBLC (BT/LL)': 'iblc_llw_tpl',
}

FUEL_MAP = {
    'PETROL': 'PETROL',
    'DIESEL': 'GASOIL',
    'PARAFFIN': 'KEROSENE',
}
def norm(s):
    return re.sub(r'[^A-Z0-9/()]+', ' ', (str(s or '').strip().upper())).strip()

def to_decimal(v):
    if v is None:
        return Decimal('0')
    if isinstance(v, (int, float)):
        return Decimal(str(v))
    s = str(v).strip()
    if s in ('', '-', '—'):
        return Decimal('0')
    s = s.replace(',', '').replace(' ', '')
    try:
        return Decimal(s)
    except InvalidOperation:
        raise ValueError('Cannot parse number: %r' % (v,))

wb = openpyxl.load_workbook(XLSX_PATH, data_only=True)
ws = wb.active

# find header row
header_row = None
for r in range(1, min(ws.max_row, 200) + 1):
    vals = [norm(ws.cell(r, c).value) for c in range(1, min(ws.max_column, 40) + 1)]
    if 'PETROL' in vals and 'DIESEL' in vals and 'PARAFFIN' in vals:
        header_row = r
        break

if not header_row:
    raise SystemExit('ERROR: Header row not found')

fuel_actual_col = {}
for c in range(1, ws.max_column + 1):
    v = norm(ws.cell(header_row, c).value)
    if v in FUEL_MAP:
        deemed = norm(ws.cell(header_row + 1, c).value)
        actual = norm(ws.cell(header_row + 1, c + 1).value)
        if deemed == 'DEEMED' and actual == 'ACTUAL':
            fuel_actual_col[v] = c + 1

label_row = {}
for r in range(header_row + 2, min(ws.max_row, header_row + 150) + 1):
    label = norm(ws.cell(r, 1).value)
    if label in LABEL_TO_FIELD and label not in label_row:
        label_row[label] = r
run = PricingRun.objects.get(id=RUN_ID)

print('WRITE PLAN ONLY (NO DB CHANGES)')
print('XLSX:', XLSX_PATH)
print('RUN:', run.id, run.run_date, run.status)
print()
print('Detected ACTUAL columns (1-based Excel indices):', {k: int(v) for k, v in fuel_actual_col.items()})
print('Detected label rows:', {k: int(v) for k, v in label_row.items()})
print()

route = Route.objects.filter(excel_column=TARGET_ROUTE_COL).first()
if not route:
    raise SystemExit('ERROR: Route with excel_column=%s not found' % TARGET_ROUTE_COL)

print('='*90)
print('TARGET ROUTE:', 'id=%s col=%s name=%s' % (route.id, route.excel_column, route.route_name))
print('TARGET TABLE: er_pricing_routepricingresult (unique by run+fuel+route)')
print()

for excel_fuel, db_code in FUEL_MAP.items():
    fuel = FuelProduct.objects.get(code=db_code)

    rpr = RoutePricingResult.objects.filter(run=run, fuel=fuel, route=route).first()
    exists = 'YES' if rpr else 'NO'
    print('FUEL:', excel_fuel, '| DB_CODE:', db_code, '| EXISTING ROW:', exists)

    actual_col = fuel_actual_col.get(excel_fuel)
    if not actual_col:
        print('  ERROR: Could not find ACTUAL column for', excel_fuel)
        print()
        continue

    for label, field in LABEL_TO_FIELD.items():
        rr = label_row.get(label)
        if not rr:
            print('  MISSING ROW:', label)
            continue
        new_val = to_decimal(ws.cell(rr, actual_col).value)
        cur_val = getattr(rpr, field, None) if rpr else None
        print('  %-28s -> %-45s : %10s -> %s' % (
            label, ('er_pricing_routepricingresult.' + field),
            str(cur_val), str(new_val)
        ))
    print()

print('NOTE: Change and Percentage Change are computed in the system; not imported from Excel.')
