from er_pricing.models import PricingRun, FuelProduct, PriceBuildUpResult

run = PricingRun.objects.get(id=2)

print(f"Using run: {run.id} | {run.run_date} | {run.status}")
print("FUEL | deemed_pump_price_mwk_l | pct_change_pump | pump_price_tpl | pump_price_mwk_l")

for f in FuelProduct.objects.all().order_by("name"):
    p = PriceBuildUpResult.objects.filter(run=run, fuel=f).first()
    if not p:
        print(f"{f.code} | NO PBR ROW")
        continue

    print(
        f"{f.code} | "
        f"{p.deemed_pump_price_mwk_l} | "
        f"{p.pct_change_pump} | "
        f"{p.pump_price_tpl} | "
        f"{p.pump_price_mwk_l}"
    )
