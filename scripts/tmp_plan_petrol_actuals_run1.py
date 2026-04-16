import json
from decimal import Decimal
from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput, RoutePricingResult

RUN_ID = 1
FUEL_CODE = "PETROL"
PATH = "/data/er_pricing/petrol_deemed_all_routes_jan2023.json"

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

rows = json.load(open(PATH))
assert isinstance(rows, list), type(rows)

# Build JSON map 1->B, 2->C...
json_by_col = {}
for item in rows:
    idx = int(item["excel_column_index"])
    col = chr(ord("A") + idx)
    json_by_col[col] = item

qs = (
    RoutePricingInput.objects
    .select_related("route")
    .filter(run=run, fuel=fuel)
    .order_by("route__excel_column")
)

print("")
print("WRITE PLAN ONLY (NO DB CHANGES)")
print("TABLE: er_pricing_routepricingresult")
print("FIELD: iblc_llw_tpl")
print("RUN:", run.id, run.run_date, run.status, "| FUEL:", fuel.code)
print("JSON_ROWS:", len(rows), "| DB_INPUT_ROWS:", qs.count())
print("")
for rpi in qs:
    col = (rpi.route.excel_column or "").strip()
    j = json_by_col.get(col)

    if not j:
        continue

    new_val = (
        Decimal(str(j["deemed_fob_tpl"])) +
        Decimal(str(j["deemed_storage_loss_tpl"])) +
        Decimal(str(j["deemed_handling_tpl"])) +
        Decimal(str(j["deemed_railage_tpl"])) +
        Decimal(str(j["deemed_road_freight_tpl"])) +
        Decimal(str(j["deemed_clearing_handling_tpl"])) +
        Decimal(str(j["deemed_brokers_commission_tpl"])) +
        Decimal(str(j["deemed_git_insurance_tpl"]))
    )

    rpr = RoutePricingResult.objects.filter(
        run=run,
        fuel=fuel,
        route=rpi.route
    ).first()

    current = None if not rpr else rpr.iblc_llw_tpl

    print(
        "ROUTE_ID=", rpi.route.id,
        "| COL=", col,
        "| ROUTE=", rpi.route.route_name,
        "| CURRENT=", current,
        "| NEW=", new_val
    )
