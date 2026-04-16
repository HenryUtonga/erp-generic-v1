#!/usr/bin/env python3
from pathlib import Path

MODELS = Path("/opt/workflow/django/er_pricing/models.py")

NEEDLE = "    storage_loss_pct = models.DecimalField(max_digits=6, decimal_places=3, default=0.5)\n"

INSERT = (
    "    # AA17: Storage loss (%) - Mbeya (blank label in Excel; used for AA18)\n"
    "    storage_loss_mbeya_pct = models.DecimalField(max_digits=6, decimal_places=3, default=0)\n"
)

def main():
    text = MODELS.read_text(encoding="utf-8")
    if "storage_loss_mbeya_pct" in text:
        print("OK: storage_loss_mbeya_pct already exists. No change.")
        return

    if NEEDLE not in text:
        raise SystemExit("ERROR: Could not find the storage_loss_pct line to insert after.")

    text = text.replace(NEEDLE, NEEDLE + INSERT)
    MODELS.write_text(text, encoding="utf-8")
    print("OK: Added storage_loss_mbeya_pct under storage_loss_pct")

if __name__ == "__main__":
    main()
