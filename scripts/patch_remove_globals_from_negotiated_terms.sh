#!/usr/bin/env bash
set -euo pipefail
cd /opt/workflow

echo "[1/2] Patching TERM_KEYS in /app/er_pricing/views.py ..."

sudo docker compose exec -T web python3 - <<'PY'
from pathlib import Path
import re

p = Path("/app/er_pricing/views.py")
t = p.read_text(encoding="utf-8")

# Replace the TERM_KEYS list completely with a version that excludes global/default fields:
# Removed: platts_fob_usd_mt, usd_mwk_rate, finance_factor, density
new_block = """TERM_KEYS = [
    ("ex_tank_margin_usd_mt", "Ex-Tank Margin (US$/MT)"),

    # NOTE: The following are intentionally NOT negotiated anymore because they are global defaults:
    # - platts_fob_usd_mt
    # - usd_mwk_rate
    # - finance_factor
    # - density

    ("storage_loss_pct", "Storage Loss (%)"),
    ("handling_usd_m3", "Handling (US$/m³)"),
    ("rail_usd_tonne", "Rail (US$/tonne)"),
    ("railage_chil_chpk_tpl", "Railage (Chil-Chpk) (TPL)"),
    ("railage_bt_ll_mk_tonne", "Railage (BT-LL) (MWK/tonne)"),
    ("road_forex_usd_m3", "Road Forex (US$/m³)"),
    ("road_tpl", "Road Freight (TPL)"),
    ("clearing_handling_tpl", "Clearing & Handling (TPL)"),
    ("rail_loss_pct", "Rail Loss (%)"),
    ("road_loss_pct", "Road Loss (%)"),
    ("duty_tpl", "Duty (TPL)"),
    ("excise_duty_tpl", "Excise Duty (TPL)"),
    ("route_share_pct", "Route Share (%)"),
    ("deemed_iblc_tpl", "Deemed IBLC (TPL)"),
]
"""

m = re.search(r"^TERM_KEYS\s*=\s*\[.*?\]\s*$", t, flags=re.S | re.M)
if not m:
    raise SystemExit("ERROR: Could not find TERM_KEYS block in views.py")

t2 = t[:m.start()] + new_block + t[m.end():]
p.write_text(t2, encoding="utf-8")
print("OK: TERM_KEYS updated (globals removed)")
PY

echo "[2/2] Restarting web..."
sudo docker compose restart web

echo "DONE."
