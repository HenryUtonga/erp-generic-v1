from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old = "from er_pricing.models import PriceBuildUpResult\n"

if old in text:
    text = text.replace(old, "")
    path.write_text(text)
    print("Removed unused PriceBuildUpResult import.")
else:
    print("Import not found — nothing changed.")
