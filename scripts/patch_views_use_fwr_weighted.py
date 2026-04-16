from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old = """    # DEEMED: use previous run ACTUAL weighted with previous run shares (deemed = last actual)
    deemed_roll = weighted_rollup(prev_run, shares_prev, ignore_shares=(not bool(shares_prev))) if prev_run else {}
    # ACTUAL: keep weighting by current run route_share_pct
    actual_roll = weighted_rollup(run, shares_current)
    # Build-up section (Duty/Levies/Margins) should NOT depend on shares.
    # Pull ACTUAL from current run PriceBuildUpResult,
    # -----------------------------------------------------------------
    from er_pricing.models import PriceBuildUpResult, FuelWeightedResult
"""

new = """    # DEEMED: use previous run ACTUAL weighted with previous run shares (deemed = last actual)
    deemed_roll = weighted_rollup(prev_run, shares_prev, ignore_shares=(not bool(shares_prev))) if prev_run else {}
    # ACTUAL: keep weighting by current run route_share_pct
    actual_roll = weighted_rollup(run, shares_current)

    # Prefer persisted weighted summary values from FuelWeightedResult when available.
    from er_pricing.models import PriceBuildUpResult, FuelWeightedResult

    def _attach_fwr_rollup(block: dict, fwr):
        if not fwr:
            return
        block["FOB"] = _d(getattr(fwr, "fob_tpl", 0))
        block["RAILAGE"] = _d(getattr(fwr, "railage_tpl", 0))
        block["ROAD_FREIGHT"] = _d(getattr(fwr, "road_freight_tpl", 0))
        block["CLEARING_AND_HANDLING_CHARGES"] = _d(getattr(fwr, "clearing_handling_tpl", 0))
        block["BROKERS_COMMISSION"] = _d(getattr(fwr, "broker_commission_tpl", 0))
        block["GIT_INSURANCE"] = _d(getattr(fwr, "git_insurance_tpl", 0))
        block["FINANCE_CHARGE"] = _d(getattr(fwr, "finance_charge_tpl", 0))
        block["LOSSES"] = _d(getattr(fwr, "losses_tpl", 0))
        block["IBLC_BT_LL"] = _d(getattr(fwr, "wiblc_tpl", 0))
"""

old2 = """    # Attach for each fuel
    fuels = FuelProduct.objects.all()
    for fuel in fuels:
        code = (fuel.code or '').upper()
        a_block = _ensure_block(actual_roll, code)
        d_block = _ensure_block(deemed_roll, code)
        # DEEMED IBLC should come from the stored build result logic,
        pbr_actual = PriceBuildUpResult.objects.filter(run=run, fuel=fuel).first()
        _attach_pbr(a_block, pbr_actual)

        pbr_deemed = PriceBuildUpResult.objects.filter(run=prev_run, fuel=fuel).first() if prev_run else None
        _attach_pbr(d_block, pbr_deemed)
"""

new2 = """    # Attach for each fuel
    fuels = FuelProduct.objects.all()
    for fuel in fuels:
        code = (fuel.code or '').upper()
        a_block = _ensure_block(actual_roll, code)
        d_block = _ensure_block(deemed_roll, code)

        # Prefer persisted weighted actual summary from FuelWeightedResult
        fwr_actual = FuelWeightedResult.objects.filter(run=run, fuel=fuel).first()
        _attach_fwr_rollup(a_block, fwr_actual)

        # Deemed weighted summary comes from previous run according to the same carry-forward chain
        fwr_deemed = FuelWeightedResult.objects.filter(run=prev_run, fuel=fuel).first() if prev_run else None
        _attach_fwr_rollup(d_block, fwr_deemed)

        # DEEMED IBLC should come from the stored build result logic,
        pbr_actual = PriceBuildUpResult.objects.filter(run=run, fuel=fuel).first()
        _attach_pbr(a_block, pbr_actual)

        pbr_deemed = PriceBuildUpResult.objects.filter(run=prev_run, fuel=fuel).first() if prev_run else None
        _attach_pbr(d_block, pbr_deemed)
"""

if old not in text:
    raise SystemExit("First target block not found. No changes made.")

if old2 not in text:
    raise SystemExit("Second target block not found. No changes made.")

text = text.replace(old, new, 1)
text = text.replace(old2, new2, 1)

path.write_text(text)
print("Patched:", path)
