from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/engine_buildup.py")
text = path.read_text()

old = """    # 4) persist FuelWeightedResult
    fwr, _ = FuelWeightedResult.objects.get_or_create(run=run, fuel=fuel)
    fwr.wiblc_tpl = bi.actual_iblc
    fwr.diblc_tpl = bi.deemed_iblc
    fwr.change_tpl = bi.actual_iblc - bi.deemed_iblc
    fwr.pct_change = (fwr.change_tpl / fwr.diblc_tpl) if fwr.diblc_tpl not in (None, ZERO) else ZERO
    fwr.trigger_5pct = bool(fwr.pct_change >= Decimal("0.05"))
    fwr.save()
"""

new = """    # 4) persist FuelWeightedResult
    def _route_sum(run_obj, fuel_obj, expr):
        return _weighted_sum(run_obj, fuel_obj, expr)

    fwr, _ = FuelWeightedResult.objects.get_or_create(run=run, fuel=fuel)

    # Weighted route-side actual summary lines
    fwr.fob_tpl = _route_sum(run, fuel, lambda r: r.fob_tpl)
    fwr.railage_tpl = _route_sum(run, fuel, lambda r: r.rail_tpl)
    fwr.road_freight_tpl = _route_sum(run, fuel, lambda r: r.road_tpl)
    fwr.clearing_handling_tpl = _route_sum(run, fuel, lambda r: r.clearing_handling_tpl)
    fwr.broker_commission_tpl = _route_sum(run, fuel, lambda r: r.broker_commission_tpl)
    fwr.git_insurance_tpl = _route_sum(run, fuel, lambda r: r.git_ins_tpl)
    fwr.losses_tpl = _weighted_sum(
        run,
        fuel,
        lambda r: (
            _d(r.storage_loss_tpl)
            + _d(r.rail_loss_tpl)
            + _d(r.rail_storage_loss_tpl)
            + _d(r.road_loss_tpl)
        ),
    )

    # Finance charge derived from the active weighted route inputs
    def _finance_expr(r):
        density = _d(getattr(r, "density", 0))
        ff = _d(getattr(r, "finance_factor", 0))
        usd = _d(getattr(r, "usd_mwk_rate", 0))
        fob_usd_mt = _d(getattr(r, "platts_fob_usd_mt", 0))
        if density in (None, ZERO):
            return ZERO
        return ((ff - Decimal("1")) * usd * fob_usd_mt) / density

    fwr.finance_charge_tpl = _weighted_sum(run, fuel, _finance_expr)

    # Weighted IBLC comparison fields
    fwr.wiblc_tpl = bi.actual_iblc
    fwr.diblc_tpl = bi.deemed_iblc
    fwr.change_tpl = bi.actual_iblc - bi.deemed_iblc
    fwr.pct_change = (fwr.change_tpl / fwr.diblc_tpl) if fwr.diblc_tpl not in (None, ZERO) else ZERO
    fwr.trigger_5pct = bool(fwr.pct_change >= Decimal("0.05"))
    fwr.save()
"""

if old not in text:
    raise SystemExit("Target FuelWeightedResult persistence block not found. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)
print("Patched:", path)
