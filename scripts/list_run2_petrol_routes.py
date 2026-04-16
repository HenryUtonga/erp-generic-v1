from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput

RUN_ID = 2  # Run 2 (change if your Run 2 has a different ID)
FUEL_CODE = "PETROL"  # your FuelProduct code/name; we will confirm by output

run = PricingRun.objects.get(id=RUN_ID)

# Try to find the fuel product by code or name
fuel = FuelProduct.objects.filter(code__iexact=FUEL_CODE).first() or FuelProduct.objects.filter(name__iexact=FUEL_CODE).first()
if not fuel:
    print("ERROR: FuelProduct PETROL not found. Available fuels are:")
    for f in FuelProduct.objects.all():
        print(f"- id={f.id} code={getattr(f,'code',None)} name={getattr(f,'name',None)}")
    raise SystemExit(1)

qs = (
    RoutePricingInput.objects
    .filter(run=run, fuel=fuel)
    .select_related("route")
    .order_by("route__id")
)

print(f"Run={run.id} date={run.run_date} | Fuel={fuel.id} {getattr(fuel,'code',None)} {getattr(fuel,'name',None)}")
print(f"Total PETROL route inputs: {qs.count()}")
print("route_id | excel_column | route_name | is_active")
for rpi in qs:
    route = rpi.route
    print(f"{route.id} | {getattr(route,'excel_column','')} | {route.route_name} | {rpi.is_active}")
