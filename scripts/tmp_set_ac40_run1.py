from decimal import Decimal
from er_pricing.models import PricingRun, FuelProduct, BuildUpUserInput

RUN_ID = 1
NEW_AC40 = Decimal("8067")

run = PricingRun.objects.get(id=RUN_ID)

print("SETTING AC40 (Gross Margin) =", NEW_AC40, "FOR RUN", RUN_ID)

for code in ["PETROL", "GASOIL", "KEROSENE"]:
    fuel = FuelProduct.objects.get(code=code)
    ui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)

    old = ui.ac40
    ui.ac40 = NEW_AC40
    ui.save()

    print(
        "FUEL:", code,
        "| BuildUpUserInput id=", ui.id,
        "| ac40:", old, "->", ui.ac40
    )

print("\nDONE: AC40 updated for all fuels.")
