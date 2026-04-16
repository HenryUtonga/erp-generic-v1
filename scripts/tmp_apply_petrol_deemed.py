import json
from decimal import Decimal
from django.db import transaction
from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput

RUN_ID = 1
FUEL_CODE = "PETROL"
PATH = "/data/er_pricing/petrol_deemed_all_routes_jan2023.json"

run = PricingRun.objects.get(id=RUN_ID)

if run.status == "APPROVED":
    raise SystemExit("Refusing to modify an APPROVED run.")

fuel = FuelProduct.objects.get(code=FUEL_CODE)
rows = json.load(open(PATH))
assert isinstance(rows, list), type(rows)

# Map JSON 1->B, 2->C, ...
json_by_col = {}
for item in rows:
    idx = int(item["excel_column_index"])
    col = chr(ord("A") + idx)
    json_by_col[col] = item

qs = (
    RoutePricingInput.objects
    .select_related("route")
    .filter(run=run, fuel=fuel)
)

to_update = []
ignored = 0

for rpi in qs:
    col = (rpi.route.excel_column or "").strip()
    j = json_by_col.get(col)

    if not j:
        ignored += 1
        continue

    new_deemed_iblc = (
        Decimal(str(j["deemed_fob_tpl"])) +
        Decimal(str(j["deemed_storage_loss_tpl"])) +
        Decimal(str(j["deemed_handling_tpl"])) +
        Decimal(str(j["deemed_railage_tpl"])) +
        Decimal(str(j["deemed_road_freight_tpl"])) +
        Decimal(str(j["deemed_clearing_handling_tpl"])) +
        Decimal(str(j["deemed_brokers_commission_tpl"])) +
        Decimal(str(j["deemed_git_insurance_tpl"]))
    )

    rpi.deemed_iblc_tpl = new_deemed_iblc
    to_update.append(rpi)

with transaction.atomic():
    RoutePricingInput.objects.bulk_update(to_update, ["deemed_iblc_tpl"])

print("UPDATED deemed_iblc_tpl")
print("RUN:", run.id, run.run_date, run.status, "| FUEL:", fuel.code)
print("JSON_ROWS:", len(rows))
print("UPDATED_ROWS:", len(to_update))
print("IGNORED_ROWS:", ignored)
