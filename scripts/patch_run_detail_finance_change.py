from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old_block = """            out[code]["GIT_INSURANCE"] += _d(r["git_ins_tpl"]) * w

            losses = (
                _d(r["storage_loss_tpl"]) +
                _d(r["rail_loss_tpl"]) +
                _d(r["rail_storage_loss_tpl"]) +
                _d(r["road_loss_tpl"])
            )
            out[code]["LOSSES"] += losses * w

            # Best-fit for "IBLC (BT/LL)" line in template:
            out[code]["IBLC_BT_LL"] += _d(r["iblc_llw_tpl"]) * w
"""

new_block = """            out[code]["GIT_INSURANCE"] += _d(r["git_ins_tpl"]) * w

            # Finance Charge/Com.: derive from the route input finance factor.
            # Excel-style seed view expectation for historical seeded run:
            # ((finance_factor - 1) * usd_mwk_rate * platts_fob_usd_mt / density) weighted by share
            ff = _d(r.get("finance_factor"))
            usd = _d(r.get("usd_mwk_rate"))
            fob_usd_mt = _d(r.get("platts_fob_usd_mt"))
            density = _d(r.get("density"))
            finance_charge = Decimal("0")
            if density not in (None, Decimal("0")) and ff not in (None, Decimal("0")):
                finance_charge = ((ff - Decimal("1")) * usd * fob_usd_mt) / density
            out[code]["FINANCE_CHARGE"] += finance_charge * w

            losses = (
                _d(r["storage_loss_tpl"]) +
                _d(r["rail_loss_tpl"]) +
                _d(r["rail_storage_loss_tpl"]) +
                _d(r["road_loss_tpl"])
            )
            out[code]["LOSSES"] += losses * w

            # Best-fit for "IBLC (BT/LL)" line in template:
            out[code]["IBLC_BT_LL"] += _d(r["iblc_llw_tpl"]) * w
"""

old_change = """    def compute_change_lines(code: str, deemed: dict, actual: dict):
        # Change row: absolute IBLC change (Actual - Deemed)
        d_iblc = _d(deemed.get("IBLC_BT_LL"))
        a_iblc = _d(actual.get("IBLC_BT_LL"))
        ch_abs = a_iblc - d_iblc

        # Excel rule: Percentage Change = Change / 100 (unit conversion only)
        pct = (ch_abs / d_iblc) if d_iblc not in (None, Decimal("0")) else Decimal("0")

        # Display behavior: Change shows in both columns, Percentage Change shows in ACTUAL only
        deemed["CHANGE"] = ch_abs
        actual["CHANGE"] = ch_abs
        deemed["PERCENTAGE_CHANGE"] = ""
        actual["PERCENTAGE_CHANGE"] = pct
"""

new_change = """    def compute_change_lines(code: str, deemed: dict, actual: dict):
        # UI/Excel expectation:
        # - "Change" row should be blank
        # - "Percentage Change" row should show ((Actual - Deemed) / Deemed) * 100 in ACTUAL only
        d_iblc = _d(deemed.get("IBLC_BT_LL"))
        a_iblc = _d(actual.get("IBLC_BT_LL"))
        pct = ((a_iblc - d_iblc) / d_iblc * Decimal("100")) if d_iblc not in (None, Decimal("0")) else Decimal("0")

        deemed["CHANGE"] = ""
        actual["CHANGE"] = ""
        deemed["PERCENTAGE_CHANGE"] = ""
        actual["PERCENTAGE_CHANGE"] = pct
"""

if old_block not in text:
    raise SystemExit("Could not find route rollup block to patch.")

if old_change not in text:
    raise SystemExit("Could not find compute_change_lines block to patch.")

text = text.replace(old_block, new_block, 1)
text = text.replace(old_change, new_change, 1)

path.write_text(text)
print("Patched:", path)
