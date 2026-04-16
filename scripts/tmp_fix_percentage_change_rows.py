from pathlib import Path
import re

p = Path("er_pricing/views.py")
s = p.read_text()

# 1) In _attach_pbr: DO NOT set PERCENTAGE_CHANGE from pbr.
# Replace the existing line:
#   block['PERCENTAGE_CHANGE'] = _d(getattr(pbr, 'pct_change_pump', 0))
# with:
#   block['PCT_CHANGE_PUMP'] = pct_change_pump * 100
s_new = re.sub(
    r"^\s*block\['PERCENTAGE_CHANGE'\]\s*=\s*_d\(getattr\(pbr,\s*'pct_change_pump',\s*0\)\)\s*$",
    "        # Pump % change (stored as fraction e.g. -0.0836 == -8.36%)\n"
    "        pct = _d(getattr(pbr, 'pct_change_pump', 0))\n"
    "        block['PCT_CHANGE_PUMP'] = pct * Decimal('100')",
    s,
    flags=re.M,
    count=1
)

if s_new == s:
    print("WARN: Did not find the PERCENTAGE_CHANGE <- pct_change_pump line to replace (maybe already moved).")
else:
    s = s_new
    print("OK: moved pct_change_pump display into PCT_CHANGE_PUMP")

# 2) Ensure compute_change_lines does NOT overwrite the pump % row AND keeps PERCENTAGE_CHANGE as zero.
# We'll replace compute_change_lines body with a minimal stable version.
pat = re.compile(r"def compute_change_lines\(.*?\n\s*def apply_price_stabilization", re.S)
m = pat.search(s)
if not m:
    raise SystemExit("ERROR: compute_change_lines block not found (views.py may already be corrupted).")

replacement = """def compute_change_lines(code: str, deemed: dict, actual: dict):
        # Keep this Percentage Change row at ZERO/blank as requested.
        deemed["PERCENTAGE_CHANGE"] = Decimal("0")
        actual["PERCENTAGE_CHANGE"] = Decimal("0")

        # Change row (if you still want something here) – keep absolute IBLC change:
        d_iblc = _d(deemed.get("IBLC_BT_LL"))
        a_iblc = _d(actual.get("IBLC_BT_LL"))
        ch_abs = a_iblc - d_iblc
        deemed["CHANGE"] = ch_abs
        actual["CHANGE"] = ch_abs

    def apply_price_stabilization"""

s = s[:m.start()] + replacement + s[m.end():]
p.write_text(s)
print("OK: compute_change_lines replaced (PERCENTAGE_CHANGE forced to 0; pump % is separate).")
