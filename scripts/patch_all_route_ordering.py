from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

text = text.replace(
    '.order_by("fuel__code", "route__excel_column")',
    """.order_by(
                    "fuel__code",
                    "route__supplier__name",
                    "route__route_name",
                    "route__port__name",
                    "route__subport__name",
                    "route__transport_mode",
                    "route__excel_column"
                )"""
)

text = text.replace(
    '.filter(route__active=True).order_by("route__excel_column")',
    """.filter(route__active=True).order_by(
        "route__supplier__name",
        "route__route_name",
        "route__port__name",
        "route__subport__name",
        "route__transport_mode",
        "route__excel_column"
    )"""
)

text = text.replace(
    '.filter(fuel=fuel, active=True).order_by("excel_column")',
    """.filter(fuel=fuel, active=True).order_by(
            "supplier__name",
            "route_name",
            "port__name",
            "subport__name",
            "transport_mode",
            "excel_column"
        )"""
)

path.write_text(text)
print("Patched:", path)
