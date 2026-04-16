from pathlib import Path

TARGET = Path("er_pricing/views.py")
text = TARGET.read_text().splitlines()

out = []
in_compute = False
inserted = False

for i, line in enumerate(text):
    out.append(line)

    if line.startswith("def compute_build_for_run"):
        in_compute = True

    # Insert right AFTER: actual_roll = weighted_rollup(run)
    if in_compute and (line.strip() == "actual_roll = weighted_rollup(run)") and not inserted:
        out.append("")
        out.append("    # -----------------------------------------------------------------")
        out.append("    # Build-up section (Duty/Levies/Margins) should NOT depend on shares.")
        out.append("    # Pull ACTUAL from current run PriceBuildUpResult,")
        out.append("    # and DEEMED from previous run PriceBuildUpResult.")
        out.append("    # -----------------------------------------------------------------")
        out.append("    from er_pricing.models import PriceBuildUpResult")
        out.append("")
        out.append("    def _ensure_block(dct, code):")
        out.append("        if code not in dct:")
        out.append("            dct[code] = {")
        out.append("                'FOB': Decimal('0'), 'RAILAGE': Decimal('0'), 'ROAD_FREIGHT': Decimal('0'),")
        out.append("                'CLEARING_AND_HANDLING_CHARGES': Decimal('0'), 'BROKERS_COMMISSION': Decimal('0'),")
        out.append("                'GIT_INSURANCE': Decimal('0'), 'FINANCE_CHARGE': Decimal('0'), 'LOSSES': Decimal('0'),")
        out.append("                'IBLC_BT_LL': Decimal('0'), 'CHANGE': Decimal('0'), 'PERCENTAGE_CHANGE': Decimal('0'),")
        out.append("            }")
        out.append("        return dct[code]")
        out.append("")
        out.append("    def _attach_pbr(block: dict, pbr):")
        out.append("        if not pbr:")
        out.append("            return")
        out.append("        # LEVIES / FUNDS (safe getattr: some fields may not exist yet)")
        out.append("        block['ENERGY_REGULATORY_LEVY'] = _d(getattr(pbr, 'energy_reg_levy_tpl', 0))")
        out.append("        block['ROAD_LEVY'] = _d(getattr(pbr, 'road_levy_tpl', 0))")
        out.append("        block['MBS_CESS'] = _d(getattr(pbr, 'mbs_cess_tpl', 0))")
        out.append("        block['RURAL_ELECTRIFICATION_LEVY'] = _d(getattr(pbr, 'rural_electrification_levy_tpl', 0))")
        out.append("        # In your model/run_build code, AC23 is stored as storage_levy_tpl (labelled SFR Levy on screen)")
        out.append("        block['SFR_LEVY'] = _d(getattr(pbr, 'storage_levy_tpl', 0))")
        out.append("        block['DISTRIBUTION_FUND'] = _d(getattr(pbr, 'distribution_margin_tpl', 0))")
        out.append("        block['CARBON_LEVY'] = _d(getattr(pbr, 'carbon_levy_tpl', 0))  # if field exists")
        out.append("        block['IBLC_RECOVERY'] = _d(getattr(pbr, 'iblc_loss_recovery_tpl', 0))")
        out.append("        block['UNDER_RECOVERY'] = _d(getattr(pbr, 'under_recovery_tpl', 0))  # if field exists")
        out.append("")
        out.append("        # DUTY BLOCK")
        out.append("        block['DUTY_FREE_PRICE'] = _d(getattr(pbr, 'duty_free_price_tpl', 0))")
        out.append("        block['DUTY'] = _d(getattr(pbr, 'duty_tpl', 0))")
        out.append("        block['EXCISE_DUTY'] = _d(getattr(pbr, 'excise_duty_tpl', 0))")
        out.append("        block['DUTY_PAID_PRICE'] = _d(getattr(pbr, 'duty_paid_price_tpl', 0))")
        out.append("")
        out.append("        # IMPORT / MARGINS")
        out.append("        block['IMPORT_MARGIN'] = _d(getattr(pbr, 'import_margin_tpl', 0))")
        out.append("        block['IMPORTERS_PRICE'] = _d(getattr(pbr, 'importers_price_tpl', 0))")
        out.append("        block['GROSS_MARGIN'] = _d(getattr(pbr, 'gross_margin_tpl', 0))")
        out.append("        block['WHOLESALE_PRICE'] = _d(getattr(pbr, 'wholesale_price_tpl', 0))")
        out.append("        block['RETAIL_MARGIN'] = _d(getattr(pbr, 'retail_margin_tpl', 0))")
        out.append("        block['PUMP_PRICE'] = _d(getattr(pbr, 'pump_price_tpl', 0))")
        out.append("        block['KWACHA_PER_LITRE'] = _d(getattr(pbr, 'kwacha_per_litre', 0))")
        out.append("")
        out.append("    # Attach for each fuel")
        out.append("    fuels = FuelProduct.objects.all()")
        out.append("    for fuel in fuels:")
        out.append("        code = (fuel.code or '').upper()")
        out.append("        a_block = _ensure_block(actual_roll, code)")
        out.append("        d_block = _ensure_block(deemed_roll, code)")
        out.append("")
        out.append("        pbr_actual = PriceBuildUpResult.objects.filter(run=run, fuel=fuel).first()")
        out.append("        _attach_pbr(a_block, pbr_actual)")
        out.append("")
        out.append("        pbr_deemed = PriceBuildUpResult.objects.filter(run=prev_run, fuel=fuel).first() if prev_run else None")
        out.append("        _attach_pbr(d_block, pbr_deemed)")
        out.append("")
        inserted = True

    # Leave function if next top-level def starts
    if in_compute and line.startswith("def ") and not line.startswith("def compute_build_for_run"):
        in_compute = False

TARGET.write_text("\n".join(out) + "\n")

print("PATCH DONE: inserted attach_pbr =", inserted)
if not inserted:
    raise SystemExit("Patch failed: could not find insertion point (actual_roll = weighted_rollup(run)).")
