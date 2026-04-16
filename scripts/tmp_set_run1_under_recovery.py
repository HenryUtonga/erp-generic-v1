from decimal import Decimal
from er_pricing.models import PricingRun, FuelProduct, BuildUpUserInput, PriceBuildUpResult

run = PricingRun.objects.get(id=1)

vals = {
    "PETROL": Decimal("1672.00"),
    "GASOIL": Decimal("1672.00"),
    "KEROSENE": Decimal("0"),
}

for code, v in vals.items():
    fuel = FuelProduct.objects.get(code=code)

    # 1) Update AC27 (BuildUpUserInput)
    ui = BuildUpUserInput.objects.get(run=run, fuel=fuel)
    ui.ac27 = v
    ui.save(update_fields=["ac27"])

    # 2) Update stored results (PriceBuildUpResult) -> this is what Run 2 DEEMED reads
    pbr = PriceBuildUpResult.objects.filter(run=run, fuel=fuel).first()
    if not pbr:
        raise SystemExit(f"Missing PriceBuildUpResult for run=1 fuel={code}. Run build for run 1 first.")

    pbr.under_recovery_tpl = v
    pbr.save(update_fields=["under_recovery_tpl"])

    print(f"OK: Run1 {code} under_recovery set to {v}")

print("DONE")
