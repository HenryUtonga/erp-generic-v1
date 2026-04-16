from decimal import Decimal
from er_pricing.models import PricingRun, FuelProduct, PriceBuildUpResult

run = PricingRun.objects.get(id=1)

vals = {
    "PETROL":   Decimal("4154.04"),
    "GASOIL":   Decimal("5050.81"),
    "KEROSENE": Decimal("4035.10"),
}

for code, v in vals.items():
    fuel = FuelProduct.objects.get(code=code)
    pbr, _ = PriceBuildUpResult.objects.get_or_create(run=run, fuel=fuel)
    pbr.psf_fund_tpl = v
    pbr.save(update_fields=["psf_fund_tpl"])
    print("Run1", code, "psf_fund_tpl set to", v)

print("DONE")