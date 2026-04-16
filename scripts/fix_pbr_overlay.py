from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old = """        block["PUMP_PRICE"]         = _d(getattr(pbr, "pump_price_tpl", None))          # AC43
        block["KWACHA_PER_LITRE"]   = _d(getattr(pbr, "kwacha_per_litre", None))        # AC44
        block["PCT_CHANGE_PUMP"]    = _d(getattr(pbr, "pct_change_pump", 0)) * Decimal("100")
"""

new = """        block["PUMP_PRICE"]              = _d(getattr(pbr, "pump_price_tpl", None))               # AC43
        block["KWACHA_PER_LITRE"]        = _d(getattr(pbr, "kwacha_per_litre", None))             # AC44
        block["PUMP_PRICE_MWK_L"]        = _d(getattr(pbr, "pump_price_mwk_l", None))
        block["DEEMED_PUMP_PRICE_MWK_L"] = _d(getattr(pbr, "deemed_pump_price_mwk_l", None))
        block["PCT_CHANGE_PUMP"]         = _d(getattr(pbr, "pct_change_pump", 0))
"""

if old not in text:
    raise SystemExit("Target block not found exactly. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)

print("Patched:", path)
