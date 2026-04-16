from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput

RUN_ID = 2
KEEP_COLUMNS = [
    "S","T","U","V","W","X","Y","Z",
    "AA","AB","AC","AD","AE","AF",
    "AG","AH","AI","AJ","AK","AL"
]

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code="PETROL")

qs = RoutePricingInput.objects.filter(run=run, fuel=fuel).select_related("route")

for rpi in qs:
    if rpi.route.excel_column in KEEP_COLUMNS:
        rpi.is_active = True
    else:
        rpi.is_active = False
    rpi.save()

print("Run 2 PETROL routes updated.")
