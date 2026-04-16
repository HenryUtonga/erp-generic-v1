from pathlib import Path
import re

p = Path("er_pricing/views.py")
s = p.read_text()

# 1) Fix the existing pct_change_pump mapping (line ~267) to multiply by 100
s2 = re.sub(
    r"block\['PERCENTAGE_CHANGE'\]\s*=\s*_d\(getattr\(pbr,\s*'pct_change_pump',\s*0\)\)",
    "pct = _d(getattr(pbr, 'pct_change_pump', 0))\n        block['PERCENTAGE_CHANGE'] = pct * Decimal('100')",
    s,
    count=1
)

if s2 == s:
    print("WARN: Did not replace the simple PERCENTAGE_CHANGE mapping (pattern not found).")
else:
    s = s2
    print("OK: PERCENTAGE_CHANGE mapping now multiplies pct_change_pump by 100")

# 2) Replace compute_change_lines() so it does NOT overwrite PERCENTAGE_CHANGE
pattern = re.compile(r"def compute_change_lines\(.*?\n\s*def apply_price_stabilization", re.S)
m = pattern.search(s)
if not m:
    raise SystemExit("ERROR: Could not find compute_change_lines block to replace.")

replacement = """def compute_change_lines(code: str, deemed: dict, actual: dict):
        # CHANGE here is the absolute change in IBLC (BT/LL):
        # change = actual - deemed
        d_iblc = _d(deemed.get("IBLC_BT_LL"))
        a_iblc = _d(actual.get("IBLC_BT_LL"))

        ch_abs = a_iblc - d_iblc

        deemed["CHANGE"] = ch_abs
        actual["CHANGE"] = ch_abs

        # IMPORTANT:
        # Do NOT overwrite PERCENTAGE_CHANGE here.
        # PERCENTAGE_CHANGE on the screen is sourced from PriceBuildUpResult.pct_change_pump (pump % change),
        # which we seed in Run 1 and Run 2 picks as deemed.

    def apply_price_stabilization"""

s = s[:m.start()] + replacement + s[m.end():]
p.write_text(s)
print("OK: compute_change_lines replaced (no longer overwrites PERCENTAGE_CHANGE).")
