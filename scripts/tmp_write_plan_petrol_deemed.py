import json
from decimal import Decimal
from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput

RUN_ID = 1
FUEL_CODE = "PETROL"
PATH = "/data/er_pricing/petrol_deemed_all_routes_jan2023.json"

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)
rows = json.load(open(PATH))
assert isinstance(rows, list), type(rows)

# JSON index 1->B, 2->C ...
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

plan = []
ignored = []

for rpi in qs:
    col = (rpi.route.excel_column or "").strip()
    j = json_by_col.get(col)
    if not j:
        ignored.append((rpi.route.id, col, rpi.route.route_name))
        continue

    # Proposed DEEMED IBLC (TPL) from JSON components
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

    plan.append({
        "route_id": rpi.route.id,
        "excel_col": col,
        "route_name_db": rpi.route.route_name,
        "field_to_write": "RoutePricingInput.deemed_iblc_tpl",
        "current_db_value": str(rpi.deemed_iblc_tpl),
        "new_value": str(new_deemed_iblc),
        "json_route_name_excel": j.get("route_name_excel"),
        "json_excel_column_index": j.get("excel_column_index"),
        "road_loss_pct_note": j.get("deemed_road_loss_pct"),
    })

print("WRITE PLAN ONLY (NO DATABASE CHANGES)")
print("RUN:", run.id, run.run_date, run.status, "| FUEL:", fuel.code)
print("JSON_ROWS:", len(rows), "| DB_ROWS:", qs.count(), "| TO_WRITE:", len(plan), "| IGNORED:", len(ignored))
print("\n--- PLANNED WRITES ---")
for p in plan:
    print(
        f'COL={p["excel_col"]} | ROUTE_ID={p["route_id"]} | '
        f'DB_ROUTE="{p["route_name_db"]}" | FIELD={p["field_to_write"]} | '
        f'CURRENT={p["current_db_value"]} -> NEW={p["new_value"]} | '
        f'JSON_NAME="{p["json_route_name_excel"]}" | JSON_IDX={p["json_excel_column_index"]} | '
        f'NOTE road_loss_pct={p["road_loss_pct_note"]}'
    )

print("\n--- IGNORED (DB routes not present in JSON) first 25 ---")
for x in ignored[:25]:
    print("  ", x)
