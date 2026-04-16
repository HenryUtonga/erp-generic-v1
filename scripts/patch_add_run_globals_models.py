#!/usr/bin/env python3
from __future__ import annotations
import re
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path("/opt/workflow/django")
MODELS_PY = PROJECT_ROOT / "er_pricing" / "models.py"
BACKUP_DIR = Path("/opt/workflow/backups")

SNIPPET = r'''
# --- System-wide globals (v1) ---

class ERGlobalSettings(models.Model):
    """
    System-wide globals for ER Pricing (v1).
    Not per-run yet (run selection will come in v2).
    """
    exchange_rate_usd_mwk = models.DecimalField(max_digits=14, decimal_places=6, default=0)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"ER Globals (USD/MWK={self.exchange_rate_usd_mwk})"


class FuelGlobalSettings(models.Model):
    """
    System-wide fuel-specific globals (v1).
    One row per fuel product.
    """
    fuel = models.OneToOneField(FuelProduct, on_delete=models.CASCADE, related_name="global_settings")

    density = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    platts_fob_usd_mt = models.DecimalField(max_digits=14, decimal_places=4, default=0)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.fuel.code} Globals"
'''.lstrip("\n")

def main():
    if not MODELS_PY.exists():
        raise SystemExit(f"ERROR: file not found: {MODELS_PY}")

    text = MODELS_PY.read_text(encoding="utf-8")

    # Idempotency: do nothing if already present
    if re.search(r"\bclass\s+ERGlobalSettings\b", text) or re.search(r"\bclass\s+FuelGlobalSettings\b", text):
        print("OK: ERGlobalSettings/FuelGlobalSettings already present. No changes made.")
        return

    # Backup
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"models.py.bak_{stamp}"
    backup_path.write_text(text, encoding="utf-8")
    print(f"Backup written: {backup_path}")

    # Append at end of file (lowest risk)
    new_text = text.rstrip() + "\n\n" + SNIPPET + "\n"
    MODELS_PY.write_text(new_text, encoding="utf-8")
    print(f"Patched: {MODELS_PY}")

if __name__ == "__main__":
    main()
