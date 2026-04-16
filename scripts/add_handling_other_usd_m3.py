#!/usr/bin/env python3
from pathlib import Path
import re

MODELS = Path("/opt/workflow/django/er_pricing/models.py")

def main():
    text = MODELS.read_text(encoding="utf-8")

    # Safety: do not add twice
    if "handling_other_usd_m3" in text:
        print("OK: handling_other_usd_m3 already exists in models.py (no change).")
        return

    # Insert right after handling_usd_m3 field definition in RoutePricingInput
    pattern = r"(\n\s*handling_usd_m3\s*=\s*models\.DecimalField\([^\n]*\)\s*\n)"
    m = re.search(pattern, text)
    if not m:
        raise SystemExit("ERROR: Could not find handling_usd_m3 field to insert after.")

    insertion = (
        m.group(1)
        + "    # AA30 (new): Second Handling (US$/M3) input (separate from Road Forex)\n"
        + "    handling_other_usd_m3 = models.DecimalField(max_digits=10, decimal_places=4, default=0)\n"
    )

    new_text = re.sub(pattern, lambda _mm: insertion, text, count=1)
    MODELS.write_text(new_text, encoding="utf-8")
    print("OK: Added handling_other_usd_m3 under handling_usd_m3 in models.py")

if __name__ == "__main__":
    main()
