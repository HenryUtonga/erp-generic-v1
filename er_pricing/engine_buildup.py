# /app/er_pricing/engine_buildup.py
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, DivisionByZero, InvalidOperation, ROUND_HALF_UP
from typing import Dict, Optional, Tuple

from django.db import transaction

from .models import (
    PricingRun,
    FuelProduct,
    RoutePricingInput,
    RoutePricingResult,
    FuelWeightedResult,
    PriceBuildUpResult,
    BuildUpUserInput,
    FuelGlobalSettings,
)
ZERO = Decimal("0")
AUTO_RURAL_PCT = Decimal("0.045")
AUTO_ROAD_PCT = Decimal("0.11")
AUTO_ROAD_FIXED_TAMBALA = Decimal("1500")
AUTO_LEVY_TOLERANCE = Decimal("0.000001")
AUTO_LEVY_MAX_ITERS = 100


def _round_nearest_whole(x: Decimal) -> Decimal:
    return _d(x).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _d(x) -> Decimal:
    try:
        return Decimal(x or 0)
    except (InvalidOperation, TypeError):
        return ZERO


def _previous_run(run: PricingRun) -> Optional[PricingRun]:
    return (
        PricingRun.objects.filter(run_date__lt=run.run_date)
        .order_by("-run_date")
        .first()
    )


def _weighted_sum(run: PricingRun, fuel: FuelProduct, getter) -> Decimal:
    """
    Sum( value(route) * share(route)/100 ) for this run+fuel.
    Values come from RoutePricingResult (already calculated by run_build).
    Shares come from RoutePricingInput.route_share_pct.
    """
    results = RoutePricingResult.objects.filter(run=run, fuel=fuel)
    shares = {
        ri.route_id: _d(ri.route_share_pct)
        for ri in RoutePricingInput.objects.filter(run=run, fuel=fuel, is_active=True).only("route_id", "route_share_pct")
    }

    total = ZERO
    for res in results:
        pct = shares.get(res.route_id, ZERO)
        v = getter(res) or ZERO
        total += (pct / Decimal("100")) * _d(v)
    return total


@dataclass
class BuildUpInputs:
    # IBLC inputs
    actual_iblc: Decimal  # AC14 current run weighted
    deemed_iblc: Decimal  # AA14 previous run weighted (for change)

    # User inputs for AC chain
    ac19: Decimal
    ac20: Decimal
    ac21: Decimal
    ac22: Decimal
    ac23: Decimal
    ac24: Decimal
    ac25: Decimal
    ac26: Decimal
    ac27: Decimal

    ac36: Decimal
    ac38: Decimal
    ac42: Decimal

    # Fuel context
    fuel_code: str = ""


@dataclass
class BuildUpOutputs:
    change: Decimal            # AC15
    iblc_recovery: Decimal     # AC28
    pct: Decimal               # AC29
    duty_free_price: Decimal   # AC31
    duty: Decimal              # AC32
    excise: Decimal            # AC33
    duty_paid_price: Decimal   # AC34
    importers_price: Decimal   # AC37
    wholesale_price: Decimal   # AC41
    pump_price: Decimal        # AC43
    kwacha_per_litre: Decimal  # AC44


def compute_buildup_ac_chain(inp: BuildUpInputs) -> BuildUpOutputs:
    # AC15
    change = inp.actual_iblc - inp.deemed_iblc

    # AC28 = USER INPUT (IBLC Recovery) => stored in BuildUpUserInput.ac26
    iblc_recovery = inp.ac26

    # AC29 = AC28 / AC14 (percentage of recovery over actual IBLC)
    try:
        pct = (iblc_recovery / inp.actual_iblc) if inp.actual_iblc not in (None, ZERO) else ZERO
    except (DivisionByZero, InvalidOperation):
        pct = ZERO

    # Start from currently saved/default levy values, then iterate until balanced.
    is_kerosene = (getattr(inp, "fuel_code", "") or "").strip().upper() == "KEROSENE"

    road_levy = ZERO if is_kerosene else _d(inp.ac20)
    rural_levy = _d(inp.ac22)

    duty = inp.actual_iblc * Decimal("0.1")
    excise = (inp.actual_iblc + duty) * Decimal("0.1")

    out = None

    for _ in range(AUTO_LEVY_MAX_ITERS):
        # AC31 = SUM(AC14, AC19:AC27) + AC28
        duty_free_price = (
            inp.actual_iblc
            + inp.ac19 + road_levy + inp.ac21 + rural_levy + inp.ac23 + inp.ac24 + inp.ac25 + inp.ac27
            + iblc_recovery
        )

        # AC34 = SUM(AC14:AC33)
        duty_paid_price = duty_free_price + duty + excise

        # AC37 = AC34 + AC36
        importers_price = duty_paid_price + inp.ac36

        # AC41 = SUM(AC37:AC40)
        wholesale_price = importers_price + inp.ac38

        # AC43 = SUM(AC41:AC42)
        pump_price = wholesale_price + inp.ac42

        # AC44 = AC43/100
        kwacha_per_litre = pump_price / Decimal("100")

        out = BuildUpOutputs(
            change=change,
            iblc_recovery=iblc_recovery,
            pct=pct,
            duty_free_price=duty_free_price,
            duty=duty,
            excise=excise,
            duty_paid_price=duty_paid_price,
            importers_price=importers_price,
            wholesale_price=wholesale_price,
            pump_price=pump_price,
            kwacha_per_litre=kwacha_per_litre,
        )

        new_rural_levy = pump_price * AUTO_RURAL_PCT
        new_road_levy = ZERO if is_kerosene else ((pump_price * AUTO_ROAD_PCT) + AUTO_ROAD_FIXED_TAMBALA)

        if (
            abs(new_rural_levy - rural_levy) <= AUTO_LEVY_TOLERANCE
            and abs(new_road_levy - road_levy) <= AUTO_LEVY_TOLERANCE
        ):
            road_levy = new_road_levy
            rural_levy = new_rural_levy

            duty_free_price = (
                inp.actual_iblc
                + inp.ac19 + road_levy + inp.ac21 + rural_levy + inp.ac23 + inp.ac24 + inp.ac25 + inp.ac27
                + iblc_recovery
            )
            duty_paid_price = duty_free_price + duty + excise
            importers_price = duty_paid_price + inp.ac36
            wholesale_price = importers_price + inp.ac38
            pump_price = wholesale_price + inp.ac42
            kwacha_per_litre = pump_price / Decimal("100")

            out = BuildUpOutputs(
                change=change,
                iblc_recovery=iblc_recovery,
                pct=pct,
                duty_free_price=duty_free_price,
                duty=duty,
                excise=excise,
                duty_paid_price=duty_paid_price,
                importers_price=importers_price,
                wholesale_price=wholesale_price,
                pump_price=pump_price,
                kwacha_per_litre=kwacha_per_litre,
            )
            break

        road_levy = new_road_levy
        rural_levy = new_rural_levy

    if out is None:
        duty_free_price = (
            inp.actual_iblc
            + inp.ac19 + road_levy + inp.ac21 + rural_levy + inp.ac23 + inp.ac24 + inp.ac25 + inp.ac27
            + iblc_recovery
        )
        duty_paid_price = duty_free_price + duty + excise
        importers_price = duty_paid_price + inp.ac36
        wholesale_price = importers_price + inp.ac38
        pump_price = wholesale_price + inp.ac42
        kwacha_per_litre = pump_price / Decimal("100")

        out = BuildUpOutputs(
            change=change,
            iblc_recovery=iblc_recovery,
            pct=pct,
            duty_free_price=duty_free_price,
            duty=duty,
            excise=excise,
            duty_paid_price=duty_paid_price,
            importers_price=importers_price,
            wholesale_price=wholesale_price,
            pump_price=pump_price,
            kwacha_per_litre=kwacha_per_litre,
        )

    # Expose final balanced levies for caller persistence.
    out.auto_ac20 = road_levy
    out.auto_ac22 = rural_levy
    out.kwacha_per_litre_rounded = _round_nearest_whole(out.kwacha_per_litre)
    return out



@transaction.atomic
def build_weighted_iblc_only_for_run(run: PricingRun, fuel: FuelProduct) -> FuelWeightedResult:
    """
    IBLC-only build:
    - Computes weighted actual IBLC from RoutePricingResult.iblc_llw_tpl (current run)
    - Computes deemed IBLC from previous run (weighted)
    - Persists FuelWeightedResult ONLY (does NOT touch PriceBuildUpResult)
    """
    actual_iblc = _weighted_sum(run, fuel, lambda r: r.iblc_llw_tpl)

    prev = _previous_run(run)
    deemed_iblc = ZERO
    if prev:
        # DEEMED = previous run ACTUAL (do not recompute / do not depend on route shares)
        prev_fwr = FuelWeightedResult.objects.filter(run=prev, fuel=fuel).first()
        if prev_fwr:
            if getattr(prev, 'board_approved', False):
                # Board approved => next run DEEMED = previous run ACTUAL
                deemed_iblc = prev_fwr.wiblc_tpl if prev_fwr.wiblc_tpl is not None else _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)
            else:
                # Not board approved => carry forward the same DEEMED used in previous run
                deemed_iblc = prev_fwr.diblc_tpl if prev_fwr.diblc_tpl is not None else (prev_fwr.wiblc_tpl if prev_fwr.wiblc_tpl is not None else _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl))
        else:
            deemed_iblc = _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)

    fwr, _ = FuelWeightedResult.objects.get_or_create(run=run, fuel=fuel)
    fwr.wiblc_tpl = _d(actual_iblc)
    fwr.diblc_tpl = _d(deemed_iblc)
    fwr.change_tpl = _d(actual_iblc) - _d(deemed_iblc)
    fwr.pct_change = (fwr.change_tpl / fwr.diblc_tpl) if fwr.diblc_tpl not in (None, ZERO) else ZERO
    fwr.trigger_5pct = bool(fwr.pct_change >= Decimal("0.05"))
    fwr.save()
    return fwr

@transaction.atomic
def build_fuel_buildup_for_run(run: PricingRun, fuel: FuelProduct, user_inputs: Dict[str, Decimal]) -> Tuple[FuelWeightedResult, PriceBuildUpResult]:
    """
    - Computes weighted actual IBLC from RoutePricingResult.iblc_llw_tpl
    - Computes deemed IBLC from previous run (same weighted method)
    - Applies AC chain formulas
    - Persists FuelWeightedResult + PriceBuildUpResult
    """
    # 1) actual IBLC (current run)
    actual_iblc = _weighted_sum(run, fuel, lambda r: r.iblc_llw_tpl)
    # 2) deemed IBLC (previous run, board-dependent)
    prev = _previous_run(run)
    deemed_iblc = ZERO
    if prev:
        prev_fwr = FuelWeightedResult.objects.filter(run=prev, fuel=fuel).first()
        if prev_fwr:
            if getattr(prev, 'board_approved', False):
                deemed_iblc = prev_fwr.wiblc_tpl if prev_fwr.wiblc_tpl is not None else _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)
            else:
                deemed_iblc = prev_fwr.diblc_tpl if prev_fwr.diblc_tpl is not None else (prev_fwr.wiblc_tpl if prev_fwr.wiblc_tpl is not None else _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl))
        else:
            deemed_iblc = _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)

    # 3) collect user inputs (all constants are user-entered)

    # DB row per run+fuel (source of truth)
    ui_row, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)

    # v1 globals preload: if inputs are empty, seed from FuelGlobalSettings (same behaviour as Levies UI)
    try:
        fg = FuelGlobalSettings.objects.get(fuel=fuel)
    except FuelGlobalSettings.DoesNotExist:
        fg = None

    # Only seed when row is effectively blank (all zeros)
    if fg and not any([ui_row.ac19, ui_row.ac20, ui_row.ac21, ui_row.ac22, ui_row.ac23, ui_row.ac24, ui_row.ac25, ui_row.ac26, ui_row.ac27, ui_row.ac36, ui_row.ac38, ui_row.ac42]):
        ui_row.ac19 = _d(fg.ac19)
        ui_row.ac20 = _d(fg.ac20)
        ui_row.ac21 = _d(fg.ac21)
        ui_row.ac22 = _d(fg.ac22)
        ui_row.ac23 = _d(fg.ac23)
        ui_row.ac24 = _d(fg.ac24)
        ui_row.ac25 = _d(fg.ac25)
        ui_row.ac26 = _d(fg.ac26)
        ui_row.ac27 = _d(fg.ac27)

        ui_row.ac36 = _d(fg.ac36)
        ui_row.ac38 = _d(fg.ac38)
        ui_row.ac42 = _d(fg.ac42)

        # Gross margin is single-field in v1

        ui_row.save()

    # If caller provided inputs, update DB (case-insensitive keys)
    ui = { (k or "").strip().upper(): v for k, v in (user_inputs or {}).items() }
    field_map = {
        "AC19":"ac19","AC20":"ac20","AC21":"ac21","AC22":"ac22","AC23":"ac23","AC24":"ac24","AC25":"ac25","AC26":"ac26","AC27":"ac27",
        "AC36":"ac36","AC38":"ac38","AC42":"ac42",
    }
    dirty = False
    for k, attr in field_map.items():
        if k in ui:
            setattr(ui_row, attr, _d(ui[k]))
            dirty = True
    if dirty:
        ui_row.save()

    # Build inputs from DB (standardized chain for all fuels)

    if (fuel.code or "").strip().upper() == "KEROSENE":
        ui_row.ac20 = ZERO
        ui_row.save(update_fields=["ac20"])

    ui = { (k or "").strip().upper(): v for k, v in (user_inputs or {}).items() }
    bi = BuildUpInputs(
        fuel_code=(fuel.code or "").strip().upper(),
        actual_iblc=_d(actual_iblc),
        deemed_iblc=_d(deemed_iblc),

        
ac19=_d(ui_row.ac19),
        ac20=_d(ui_row.ac20),
        ac21=_d(ui_row.ac21),
        ac22=_d(ui_row.ac22),
        ac23=_d(ui_row.ac23),
        ac24=_d(ui_row.ac24),
        ac25=_d(ui_row.ac25),
        ac26=_d(ui_row.ac26),
        ac27=_d(ui_row.ac27),

        ac36=_d(ui_row.ac36),
        ac38=_d(ui_row.ac38),
        ac42=_d(ui_row.ac42),
    )

    out = compute_buildup_ac_chain(bi)

    # Persist final ruling levies back to the run row.
    ui_row.ac20 = _d(getattr(out, "auto_ac20", ui_row.ac20))
    ui_row.ac22 = _d(getattr(out, "auto_ac22", ui_row.ac22))
    ui_row.save(update_fields=["ac20", "ac22"])

    # Refresh build inputs from final saved values for consistency.
    bi.ac20 = _d(ui_row.ac20)
    bi.ac22 = _d(ui_row.ac22)

    # 4) persist FuelWeightedResult
    def _route_sum(run_obj, fuel_obj, expr):
        return _weighted_sum(run_obj, fuel_obj, expr)

    fwr, _ = FuelWeightedResult.objects.get_or_create(run=run, fuel=fuel)

    # Weighted route-side actual summary lines
    fwr.fob_tpl = _route_sum(run, fuel, lambda r: r.fob_tpl)
    fwr.railage_tpl = _route_sum(run, fuel, lambda r: r.rail_tpl)
    fwr.road_freight_tpl = _route_sum(run, fuel, lambda r: r.road_tpl)

    # Business rule:
    # CLEARING AND HANDLING CHARGES line must display:
    # clearing_handling + broker_commission + git_insurance
    _clearing_only = _route_sum(run, fuel, lambda r: r.clearing_handling_tpl)
    _broker_only = _route_sum(run, fuel, lambda r: r.broker_commission_tpl)
    _git_only = _route_sum(run, fuel, lambda r: r.git_ins_tpl)

    fwr.clearing_handling_tpl = _clearing_only + _broker_only + _git_only
    fwr.broker_commission_tpl = _broker_only
    fwr.git_insurance_tpl = _git_only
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

# 5) persist PriceBuildUpResult (store build-up chain outputs)
    pbr, _ = PriceBuildUpResult.objects.get_or_create(run=run, fuel=fuel)

    # AC outputs stored in DB
    pbr.duty_free_price_tpl = out.duty_free_price      # AC31
    pbr.duty_paid_price_tpl = out.duty_paid_price      # AC34
    pbr.importers_price_tpl = out.importers_price      # AC37
    pbr.wholesale_price_tpl = out.wholesale_price      # AC41
    pbr.kwacha_per_litre = out.kwacha_per_litre        # AC44

    # Duty + recovery
    pbr.duty_tpl = out.duty                             # AC32
    pbr.excise_duty_tpl = out.excise               # AC33
    pbr.iblc_loss_recovery_tpl = out.iblc_recovery      # AC28

    # Pump chain
    pbr.pump_price_tpl = out.pump_price                 # AC43
    pbr.pump_price_mwk_l = out.kwacha_per_litre         # AC44

    pbr.pump_price_mwk_l_rounded10 = (
        (out.kwacha_per_litre / Decimal("10")).quantize(Decimal("1")) * Decimal("10")
    )
    pbr.pump_price_mwk_l = _d(getattr(out, "kwacha_per_litre_rounded", out.kwacha_per_litre))

        # Previous-run pump price (for change)
    prev_run = _previous_run(run)
    prev_pbr = PriceBuildUpResult.objects.filter(run=prev_run, fuel=fuel).first() if prev_run else None

    prev_pump_tpl = _d(getattr(prev_pbr, "pump_price_tpl", None)) if prev_pbr else ZERO
    deemed_mwk_l = _d(getattr(prev_pbr, "pump_price_mwk_l", None)) if prev_pbr else ZERO

    # Store deemed pump MWK/L (previous run)
    pbr.deemed_pump_price_mwk_l = deemed_mwk_l

    # "Percentage Change" line per your rule: (change in tambala)/100 = MWK/L
    pbr.pct_change_pump = (out.pump_price - prev_pump_tpl) / Decimal("100")

    pbr.save()

    return fwr, pbr
