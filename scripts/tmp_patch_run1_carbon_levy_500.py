from decimal import Decimal
from django.db import transaction
from er_pricing.models import PricingRun, FuelProduct, PriceBuildUpResult, BuildUpUserInput

RUN_ID = 1
VAL = Decimal("500")

run = PricingRun.objects.get(id=RUN_ID)
fix = {"PETROL": VAL, "GASOIL": VAL, "KEROSENE": VAL}

with transaction.atomic():
    for code, v in fix.items():
        fuel = FuelProduct.objects.get(code=code)

        # Keep UI inputs consistent
        ui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)
        ui.ac25 = v
        ui.save(update_fields=["ac25"])

        # This is what DEEMED reads from in run_detail.html
        pbr, _ = PriceBuildUpResult.objects.get_or_create(run=run, fuel=fuel)
        pbr.carbon_levy_tpl = v
        pbr.save(update_fields=["carbon_levy_tpl"])

        print("PATCHED RUN1", code, "ac25=", ui.ac25, "pbr.carbon_levy_tpl=", pbr.carbon_levy_tpl)

print("OK: Run 1 Carbon Levy backfilled for deemed usage in Run 2.")

