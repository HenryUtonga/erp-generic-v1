import json
from decimal import Decimal, InvalidOperation
from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput

RUN_ID = 1
FUEL_CODE = "PETROL"
PATH = "/data/er_pricing/petrol_deemed_all_routes_jan2023.json"

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

data = json.load(open(PATH))
if not isinstance(data, dict):
    raise SystemExit(f"Expected dict JSON, got {type(data)}")

json_keys = set(data.keys())

qs = (
    RoutePricingInput.objects
    .select_related("route")
    .filter(run=run, fuel=fuel)
)

db_count = qs.count()

matched = 0
matched_by = {"excel_column": 0, "route_name": 0}
missing_in_json = []
bad_values = []
preview_updates = []

json_by_route_name = {str(k).strip(): v for k, v in data.items()}

for rpi in qs:
    col = (rpi.route.excel_column or "").strip()
    name = (rpi.route.route_name or "").strip()

    val = None
    how = None

    if col and col in data:
        val = data[col]
        how = "excel_column"
    elif name and name in json_by_route_name:
        val = json_by_route_name[name]
        how = "route_name"

    if val is None:
        missing_in_json.append((rpi.id, col, name))
        continue

    try:
        dv = Decimal(str(val).strip())
    except (InvalidOperation, AttributeError):
        bad_values.append((col, name, val))
        continue

    matched += 1
    matched_by[how] += 1
    preview_updates.append((col, name, str(dv)))

db_cols = set((rpi.route.excel_column or "").strip() for rpi in qs if rpi.route.excel_column)
json_only = sorted(list(json_keys - db_cols))[:30]

print("RUN:", run.id, run.run_date, run.status)
print("FUEL:", fuel.code)
print("JSON_KEYS:", len(json_keys))
print("DB_ROWS:", db_count)
print("MATCHED:", matched)
print("MISSING_IN_JSON:", len(missing_in_json))
print("BAD_VALUES:", len(bad_values))
print("JSON_ONLY_KEYS_SAMPLE:", json_only)

print("\nPREVIEW_FIRST_15_UPDATES:")
for row in preview_updates[:15]:
    print("  ", row)
