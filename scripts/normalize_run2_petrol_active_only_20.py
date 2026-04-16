from er_pricing.models import PricingRun, FuelProduct, RoutePricingInput

RUN_ID = 2
FUEL_CODE = "PETROL"
KEEP = {"S","T","U","V","W","X","Y","Z","AA","AB","AC","AD","AE","AF","AG","AH","AI","AJ","AK","AL"}

run = PricingRun.objects.get(id=RUN_ID)
fuel = FuelProduct.objects.get(code=FUEL_CODE)

qs = RoutePricingInput.objects.filter(run=run, fuel=fuel).select_related("route")

total = qs.count()
on = 0
off = 0

for rpi in qs:
    rpi.is_active = (rpi.route.excel_column in KEEP)
    rpi.save(update_fields=["is_active"])
    if rpi.is_active:
        on += 1
    else:
        off += 1

print("Run", RUN_ID, FUEL_CODE, "total rows:", total, "active:", on, "inactive:", off)
