from er_pricing.models import Route, RoutePricingInput

KEEP = [
    "B","C","D","E","F","G","H","I","J","K","L","M",
    "S","T","U","V","W","X","Y","Z",
    "AA","AB","AC","AD","AE","AF","AG","AH","AI","AJ","AK","AL","AM","AN","AO","AP","AQ","AR","AS","AT",
]

extra_routes = (Route.objects
    .filter(fuel__code="PETROL")
    .exclude(excel_column__in=KEEP)
    .order_by("excel_column","id")
)

print("Extra PETROL routes:", extra_routes.count())
print("excel_column | route_id | run_id | fuel_code | is_active")

for r in extra_routes:
    refs = (RoutePricingInput.objects
            .filter(route=r)
            .select_related("run","fuel")
            .values_list("run_id", "fuel__code", "is_active")
           )

    if not refs:
        print(f"{r.excel_column:>4} | {r.id:>6} | (NO RPI) | - | -")
        continue

    for run_id, fuel_code, is_active in refs:
        print(f"{r.excel_column:>4} | {r.id:>6} | {run_id:>5} | {fuel_code:>7} | {is_active}")

