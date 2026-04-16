from er_pricing.models import (
    PricingRun, FuelProduct,
    Route, RoutePricingInput,
    RouteNegotiatedValue,
)

# SAFETY: default is DRY RUN
DRY_RUN = False

RUN_ID = 2
FUEL_CODE = "PETROL"

KEEP = [
    "B","C","D","E","F","G","H","I","J","K","L","M",
    "S","T","U","V","W","X","Y","Z",
    "AA","AB","AC","AD","AE","AF","AG","AH","AI","AJ","AK","AL","AM","AN","AO","AP","AQ","AR","AS","AT",
]

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

extra_routes = (Route.objects
    .filter(fuel=fuel)
    .exclude(excel_column__in=KEEP)
    .order_by("excel_column", "id")
)

print(f"Run={run.id} Fuel={fuel.code}")
print("KEEP (real 40) count:", len(KEEP))
print("Extra routes to delete:", extra_routes.count())

# 1) RoutePricingInput rows referencing these routes (should be only run=2 fuel=PETROL)
rpi_qs = RoutePricingInput.objects.filter(run=run, fuel=fuel, route__in=extra_routes)
print("RoutePricingInput rows to delete:", rpi_qs.count())

# 2) Negotiated values referencing these routes
rnv_qs = RouteNegotiatedValue.objects.filter(route__in=extra_routes)
print("RouteNegotiatedValue rows to delete:", rnv_qs.count())

# Safety check: ensure no other runs/fuels reference these routes
other_rpi = (RoutePricingInput.objects
    .filter(route__in=extra_routes)
    .exclude(run=run, fuel=fuel)
)
print("SAFETY other RoutePricingInput refs (must be 0):", other_rpi.count())

if other_rpi.exists():
    print("ABORT: Found unexpected references outside Run 2 PETROL.")
    for row in other_rpi.select_related("run", "fuel", "route").order_by("run_id")[:50]:
        print(" -", row.run_id, row.fuel.code, row.route.excel_column, row.route_id)
    raise SystemExit(2)

# Print what will be deleted
print("\n=== EXTRA ROUTES LIST ===")
for r in extra_routes:
    print(f"{r.excel_column:>4} | route_id={r.id} | supplier={r.supplier.name} | port={r.port.name} | name={r.route_name}")

if DRY_RUN:
    print("\nDRY_RUN=True -> no deletes executed.")
    print("If this looks correct, set DRY_RUN=False and run again.")
    raise SystemExit(0)

# DELETE ORDER (because RoutePricingInput.route is PROTECT):
# A) delete RPI rows first
deleted_rpi = rpi_qs.delete()
print("Deleted RoutePricingInput:", deleted_rpi)

# B) delete negotiated values
deleted_rnv = rnv_qs.delete()
print("Deleted RouteNegotiatedValue:", deleted_rnv)

# C) delete Route rows
deleted_routes = extra_routes.delete()
print("Deleted Route rows:", deleted_routes)

print("\nDONE: PETROL routes reduced to KEEP 40 only.")
