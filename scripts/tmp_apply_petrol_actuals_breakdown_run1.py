import json
from decimal import Decimal
from django.db import transaction
from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput, RoutePricingResult

RUN_ID = 1
FUEL_CODE = 'PETROL'
PATH = '/data/er_pricing/petrol_deemed_all_routes_jan2023.json'

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

rows = json.load(open(PATH))
assert isinstance(rows, list), type(rows)

# JSON index 1->B, 2->C, ...
json_by_col = {}
for item in rows:
    idx = int(item['excel_column_index'])
    col = chr(ord('A') + idx)
    json_by_col[col] = item

qs = (RoutePricingInput.objects
      .select_related('route')
      .filter(run=run, fuel=fuel)
      .order_by('route__excel_column'))

updated = 0
ignored = 0

with transaction.atomic():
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

        rpr, _ = RoutePricingResult.objects.get_or_create(run=run, fuel=fuel, route=rpi.route)

        rpr.fob_tpl = fob
        rpr.storage_loss_tpl = stor
        rpr.handling_tpl = hand
        rpr.rail_tpl = rail
        rpr.road_tpl = road
        rpr.clearing_handling_tpl = clear
        rpr.broker_commission_tpl = broker
        rpr.git_ins_tpl = gitins
        rpr.iblc_llw_tpl = iblc

        rpr.save(update_fields=[
            'fob_tpl','storage_loss_tpl','handling_tpl','rail_tpl','road_tpl',
            'clearing_handling_tpl','broker_commission_tpl','git_ins_tpl','iblc_llw_tpl'
        ])
        updated += 1

print('UPDATED PETROL ACTUAL BREAKDOWN (Run 1)')
print('RUN:', run.id, run.run_date, run.status, '| FUEL:', fuel.code)
print('JSON_ROWS:', len(rows))
print('UPDATED_ROUTES:', updated)
print('IGNORED_ROUTES(no JSON match):', ignored)
