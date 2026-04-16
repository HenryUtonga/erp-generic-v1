from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput

run = PricingRun.objects.get(id=2)
fuel = FuelProduct.objects.get(code="GASOIL")

qs = (
    RoutePricingInput.objects
    .filter(run=run, fuel=fuel)
    .select_related("route")
    .order_by("route__excel_column")
)

print(f"Run=2 date={run.run_date} | Fuel={fuel.id} {fuel.code} {fuel.name}")
print("Total GASOIL route inputs:", qs.count())
print("route_id | excel_column | route_name | is_active")
for rpi in qs:
    r = rpi.route
    print(f"{r.id} | {r.excel_column} | {r.route_name} | {rpi.is_active}")
