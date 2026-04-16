from er_pricing.models import PricingRun, FuelProduct, BuildUpUserInput, PriceBuildUpResult
from decimal import Decimal

run = PricingRun.objects.get(id=2)

for code in ("PETROL", "GASOIL", "KEROSENE"):
    fuel = FuelProduct.objects.get(code=code)

    # 1️⃣ Clear user input (AC25)
    ui = BuildUpUserInput.objects.get(run=run, fuel=fuel)
    ui.ac25 = Decimal("0")
    ui.save(update_fields=["ac25"])

    # 2️⃣ Clear stored result
    pbr = PriceBuildUpResult.objects.filter(run=run, fuel=fuel).first()
    if pbr:
        pbr.carbon_levy_tpl = Decimal("0")
        pbr.save(update_fields=["carbon_levy_tpl"])

print("OK: Run 2 Carbon Levy removed from ACTUAL.")
