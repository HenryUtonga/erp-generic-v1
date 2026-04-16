from pathlib import Path

models_path = Path("/opt/workflow/django/er_pricing/models.py")
views_path = Path("/opt/workflow/django/er_pricing/views.py")

models_text = models_path.read_text()
views_text = views_path.read_text()

old_model = """    run_date = models.DateField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='pricing_runs')
"""

new_model = """    run_name = models.CharField(max_length=200, blank=True, default="")
    run_date = models.DateField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='pricing_runs')
"""

if old_model not in models_text:
    raise SystemExit("Could not find PricingRun model insertion point.")

models_text = models_text.replace(old_model, new_model, 1)
models_path.write_text(models_text)

old_form = """    class Meta:
        model = PricingRun
        fields = ["run_date", "notes"]
        widgets = {"run_date": forms.DateInput(attrs={"type": "date"})}
"""

new_form = """    class Meta:
        model = PricingRun
        fields = ["run_name", "run_date", "notes"]
        widgets = {"run_date": forms.DateInput(attrs={"type": "date"})}
"""

if old_form not in views_text:
    raise SystemExit("Could not find PricingRunForm block.")

views_text = views_text.replace(old_form, new_form, 1)
views_path.write_text(views_text)

print("Patched:")
print("-", models_path)
print("-", views_path)
