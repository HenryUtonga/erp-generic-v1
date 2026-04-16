from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old = 'base_inp_qs = base_inp_qs.order_by("route__excel_column")'

new = '''base_inp_qs = base_inp_qs.order_by(
        "route__supplier__name",
        "route__route_name",
        "route__port__name",
        "route__subport__name",
        "route__transport_mode",
        "route__excel_column"
    )'''

if old not in text:
    raise SystemExit("Ordering block not found.")

text = text.replace(old, new, 1)

path.write_text(text)

print("Patched:", path)
