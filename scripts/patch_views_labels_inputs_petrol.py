#!/usr/bin/env python3
from pathlib import Path
import re

VIEWS = Path("/opt/workflow/django/er_pricing/views.py")

def main():
    text = VIEWS.read_text(encoding="utf-8")

    # --- Fix FIELD_LABELS block ---

    replacements = {
        "storage_loss_mbeya_pct": "Storage Loss (%) - Mbeya",
        "storage_loss_pct": "Storage Loss (%) - Other",
        "handling_usd_m3": "Handling (US$/M3) - Mbeya",
        "handling_other_usd_m3": "Handling (US$/M3) - Other",
        "road_forex_usd_m3": "Road Forex (US$/m³)",
        "road_tpl": "Road Freight (TPL)",
        "clearing_handling_tpl": "Clearing & Handling (TPL)",
    }

    for field, label in replacements.items():
        pattern = rf'"{field}"\s*:\s*"[^"]*"'
        if re.search(pattern, text):
            text = re.sub(pattern, f'"{field}": "{label}"', text)
        else:
            # If handling_other_usd_m3 label not present, insert it after handling_usd_m3
            if field == "handling_other_usd_m3":
                text = re.sub(
                    r'("handling_usd_m3"\s*:\s*"[^"]*",\s*\n)',
                    rf'\1    "handling_other_usd_m3": "{label}",\n',
                    text
                )

    VIEWS.write_text(text, encoding="utf-8")
    print("OK: FIELD_LABELS updated successfully.")

if __name__ == "__main__":
    main()
