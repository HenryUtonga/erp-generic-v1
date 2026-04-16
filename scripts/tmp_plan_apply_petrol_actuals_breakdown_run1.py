import json
from decimal import Decimal
from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput, RoutePricingResult

RUN_ID = 1
FUEL_CODE = 'PETROL'
PATH = '/data/er_pricing/petrol_deemed_all_routes_jan2023.json'

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

rows = json.load(open(PATH))
assert isinstance(rows, list), type(rows)

# JSON index 1->B, 2->C ...
json_by_col = {}
for item in rows:
    idx = int(item['excel_column_index'])
    col = chr(ord('A') + idx)
    json_by_col[col] = item

qs = (RoutePricingInput.objects
      .select_related('route')
      .filter(run=run, fuel=fuel)
      .order_by('route__excel_column'))

print('WRITE PLAN ONLY (NO DB CHANGES)')
print('TARGET TABLE: er_pricing_routepricingresult')
print('RUN:', run.id, run.run_date, run.status, '| FUEL:', fuel.code)
print('JSON_ROWS:', len(rows), '| DB_INPUT_ROWS:', qs.count())
print()

to_write = 0
ignored = 0

for rpi in qs:
    col = (rpi.route.excel_column or '').strip()
    j = json_by_col.get(col)
    if not j:
        ignored += 1
        continue

    fob     = Decimal(str(j['deemed_fob_tpl']))
    stor    = Decimal(str(j['deemed_storage_loss_tpl']))
    hand    = Decimal(str(j['deemed_handling_tpl']))
    rail    = Decimal(str(j['deemed_railage_tpl']))
    road    = Decimal(str(j['deemed_road_freight_tpl']))
    clear   = Decimal(str(j['deemed_clearing_handling_tpl']))
    broker  = Decimal(str(j['deemed_brokers_commission_tpl']))
    gitins  = Decimal(str(j['deemed_git_insurance_tpl']))

    iblc = fob + stor + hand + rail + road + clear + broker + gitins

    rpr = RoutePricingResult.objects.filter(run=run, fuel=fuel, route=rpi.route).first()

    print('---')
    print('ROUTE_ID=', rpi.route.id, '| COL=', col, '| ROUTE=', rpi.route.route_name)
    print('JSON_NAME=', j.get('route_name_excel'), '| JSON_IDX=', j.get('excel_column_index'))

    def show(field, newv):
        cur = getattr(rpr, field, None) if rpr else None
        print(f'er_pricing_routepricingresult.{field:25}: {cur} -> {newv}')

    show('fob_tpl', fob)
    show('storage_loss_tpl', stor)
    show('handling_tpl', hand)
    show('rail_tpl', rail)
    show('road_tpl', road)
    show('clearing_handling_tpl', clear)
    show('broker_commission_tpl', broker)
    show('git_ins_tpl', gitins)
    show('iblc_llw_tpl', iblc)

    to_write += 1

print()
print('SUMMARY: TO_WRITE=', to_write, '| IGNORED(no JSON match)=', ignored)
