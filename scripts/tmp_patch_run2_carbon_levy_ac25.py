from decimal import Decimal
from django.db import transaction
from er_pricing.models import PricingRun, FuelProduct, BuildUpUserInput, PriceBuildUpResult

RUN_ID = 2

AC25 = {
    "PETROL":   Decimal("500"),
    "GASOIL":   Decimal("500"),
    "KEROSENE": Decimal("500"),
}

run = PricingRun.objects.get(id=RUN_ID)

with transaction.atomic():
    for code, val in AC25.items():
        fuel = FuelProduct.objects.get(code=code)
        ui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)

        # Update user input
        ui.ac25 = val
        ui.save(update_fields=["ac25"])

        # Update stored build result if it already exists
        pbr = PriceBuildUpResult.objects.filter(run=run, fuel=fuel).first()
        if pbr:
            pbr.carbon_levy_tpl = val
            pbr.save(update_fields=["carbon_levy_tpl"])

        print("UPDATED:", code, "AC25 =", val)

print("OK: Run 2 Carbon Levy updated to 500.")
