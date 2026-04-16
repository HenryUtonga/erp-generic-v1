from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old = """class RouteAdminForm(forms.ModelForm):
    \"\"\"System Admin form for supplier-routes (Route == supplier).\"\"\"
    class Meta:
        model = Route
        fields = [
            "route_name",
            "fuel",
            "port",
            "subport",
            "transport_mode",
            "excel_column",
            "active",
            "supplier",
        ]
"""

new = """class RouteAdminForm(forms.ModelForm):
    \"\"\"System Admin form for supplier-routes (Route == supplier).\"\"\"

    def clean(self):
        cleaned = super().clean()
        fuel = cleaned.get("fuel")
        excel_column = (cleaned.get("excel_column") or "").strip().upper()

        # Auto-fill before uniqueness validation becomes a problem.
        if fuel and not excel_column:
            instance = self.instance or Route()
            instance.fuel = fuel
            cleaned["excel_column"] = instance._next_available_excel_column()

        return cleaned

    class Meta:
        model = Route
        fields = [
            "route_name",
            "fuel",
            "port",
            "subport",
            "transport_mode",
            "excel_column",
            "active",
            "supplier",
        ]
"""

if old not in text:
    raise SystemExit("RouteAdminForm block not found. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)
print("Patched:", path)
