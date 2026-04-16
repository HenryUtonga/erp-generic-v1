from decimal import Decimal
from er_pricing.models import PricingRun, FuelProduct, PriceBuildUpResult

run = PricingRun.objects.get(id=1)

vals = {
    "PETROL":   Decimal("-0.0836"),
    "GASOIL":   Decimal("-0.0599"),
    "KEROSENE": Decimal("-0.0246"),
}

for code, v in vals.items():
    fuel = FuelProduct.objects.get(code=code)
    pbr, _ = PriceBuildUpResult.objects.get_or_create(run=run, fuel=fuel)
    pbr.pct_change_pump = v
    pbr.save(update_fields=["pct_change_pump"])
    print("Run1", code, "pct_change_pump set to", v)

print("DONE")
