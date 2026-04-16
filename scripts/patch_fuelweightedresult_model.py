from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/models.py")
text = path.read_text()

old = """class FuelWeightedResult(models.Model):
    \"\"\"Weighted IBLC per fuel per run (Actual vs Deemed + trigger).\"\"\"
    run = models.ForeignKey(PricingRun, on_delete=models.CASCADE, related_name='fuel_weighted')
    fuel = models.ForeignKey(FuelProduct, on_delete=models.PROTECT)

    wiblc_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    diblc_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    change_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    pct_change = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    trigger_5pct = models.BooleanField(default=False)

    class Meta:
        unique_together = ('run', 'fuel')
"""

new = """class FuelWeightedResult(models.Model):
    \"\"\"Weighted per-fuel rollup for a run (route summary + IBLC Actual vs Deemed + trigger).\"\"\"
    run = models.ForeignKey(PricingRun, on_delete=models.CASCADE, related_name='fuel_weighted')
    fuel = models.ForeignKey(FuelProduct, on_delete=models.PROTECT)

    # Weighted route-side actual summary lines
    fob_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    railage_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    road_freight_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    clearing_handling_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    broker_commission_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    git_insurance_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    finance_charge_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    losses_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    # Weighted IBLC comparison fields
    wiblc_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    diblc_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    change_tpl = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    pct_change = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    trigger_5pct = models.BooleanField(default=False)

    class Meta:
        unique_together = ('run', 'fuel')
"""

if old not in text:
    raise SystemExit("FuelWeightedResult block not found exactly. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)
print("Patched:", path)
