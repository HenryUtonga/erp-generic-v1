import csv
import re
from er_pricing.models import RoutePricingInput, FuelProduct

RUN_ID = 2
FUEL_CODE = "GASOIL"
CSV_PATH = "/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"

def norm(s):
    if not s:
        return ""
    s = str(s).strip().upper()
    s = re.sub(r"\s+", "", s)
    s = s.replace("–", "-").replace("—", "-")
    return s

print("Reading CSV:", CSV_PATH)

# Build active set from CSV
in_use = set()

with open(CSV_PATH, newline="") as f:
    r = csv.DictReader(f)
    for row in r:
        if norm(row.get("fuel_code")) != FUEL_CODE:
            continue

        supplier = norm(row.get("supplier"))
        route = norm(row.get("route_main"))

        # normalize truncations
        if route == "DAR-LL":
            route = "DAR-LLW"
        if route == "BEI-LL":
            route = "BEI-LLW"

        if supplier and route:
            in_use.add((supplier, route))

print("CSV unique supplier+route pairs:", len(in_use))

fuel = FuelProduct.objects.get(code=FUEL_CODE)

qs = RoutePricingInput.objects.select_related("route","route__supplier").filter(run_id=RUN_ID, fuel=fuel)

print("DB total rows:", qs.count())

changed = 0
active = 0
inactive = 0

for inp in qs:
    sup_db = norm(inp.route.supplier.name)
    route_db = norm(inp.route.route_name)

    should_be_active = (sup_db, route_db) in in_use

    if inp.is_active != should_be_active:
        inp.is_active = should_be_active
        inp.save(update_fields=["is_active"])
        changed += 1

    if inp.is_active:
        active += 1
    else:
        inactive += 1

print("Now active:", active)
print("Now inactive:", inactive)
print("Changed rows:", changed)
