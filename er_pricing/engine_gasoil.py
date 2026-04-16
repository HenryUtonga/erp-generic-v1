from __future__ import annotations

from decimal import Decimal
from typing import Optional
ZERO = Decimal("0")

from .models import RoutePricingInput


def _d(x: Optional[Decimal]) -> Decimal:
    return x if x is not None else Decimal("0")


def gasoil_AA11_effective_rate(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA11 = X-change Rate (US$) plus Finance charge & Com
    Stored as:
      usd_mwk_rate * finance_factor
    """
    return _d(inp.usd_mwk_rate) * _d(inp.finance_factor)

def gasoil_AA12_density(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA12 = Density
    """
    return _d(inp.density)



def gasoil_AA10_fob_port_usd_mt(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA10 = FOB (Port of Discharge) (US$/MT)
    Excel: AA10 = SUM(AA8:AA9) = AA8 + AA9

    Mapping:
      AA8 -> inp.ex_tank_margin_usd_mt
      AA9 -> inp.platts_fob_usd_mt   (Platt's FOB AG)
    """
    aa8 = _d(inp.ex_tank_margin_usd_mt)
    aa9 = _d(inp.platts_fob_usd_mt)
    return aa8 + aa9

def gasoil_AA15_fob_usd_mt(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA15 = FOB US$/MT
    Using Platt's (FOB AG) input.
    """
    return gasoil_AA10_fob_port_usd_mt(inp)


def gasoil_AA16_fob_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA16 = AA15 * AA12 * AA11 / 1000 * 100
    """
    aa15 = gasoil_AA15_fob_usd_mt(inp)
    aa12 = gasoil_AA12_density(inp)
    aa11 = gasoil_AA11_effective_rate(inp)

    return (aa15 * aa12 * aa11 / Decimal("1000")) * Decimal("100")


def gasoil_AA18_storage_loss_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA18 = AA17/100 * AA16
    We map AA17 (%) to storage_loss_mbeya_pct (same approach as Petrol).
    """
    aa16 = gasoil_AA16_fob_tpl(inp)
    pct = _d(inp.storage_loss_mbeya_pct)
    return (pct / Decimal("100")) * aa16


def gasoil_AA20_handling_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA20 = AA19 * AA11 * 0.1
    We map AA19 (US$/M3) to handling_usd_m3.
    """
    aa11 = gasoil_AA11_effective_rate(inp)
    usd_m3 = _d(inp.handling_usd_m3)
    return usd_m3 * aa11 * Decimal("0.1")


def gasoil_AA31_handling2_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil Excel:
    AA31 = AA30 * AA12 * AA11 / 1000 * 100

    Mapping:
      AA30 -> handling_other_usd_m3
      AA12 -> density
      AA11 -> effective rate
    """
    aa11 = gasoil_AA11_effective_rate(inp)
    aa12 = _d(inp.density)
    usd_m3 = _d(inp.handling_other_usd_m3)
    return usd_m3 * aa12 * aa11 / Decimal("1000") * Decimal("100")


def gasoil_AA22_rail_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA22 = AA21 * AA12 * AA11 / 1000 * 100
    AA21 maps to rail_usd_tonne.
    """
    aa21 = _d(inp.rail_usd_tonne)
    aa12 = gasoil_AA12_density(inp)
    aa11 = gasoil_AA11_effective_rate(inp)
    return (aa21 * aa12 * aa11 / Decimal("1000")) * Decimal("100")


def gasoil_AA25_railage_bt_ll_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA25 = AA24 * AA12 / 1000 * 100
    AA24 is Railage (Chpk-LL) (MK/tonne) -> we store as railage_bt_ll_mk_tonne.
    Note: no AA11 here (matches your sheet).
    """
    aa24 = _d(inp.railage_bt_ll_mk_tonne)
    aa12 = gasoil_AA12_density(inp)
    return (aa24 * aa12 / Decimal("1000")) * Decimal("100")


def gasoil_AA27_rail_loss_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA27 = AA26/100 * (AA16 + AA22)
    AA26 maps to rail_loss_pct.
    """
    pct = _d(inp.rail_loss_pct)
    aa16 = gasoil_AA16_fob_tpl(inp)
    aa22 = gasoil_AA22_rail_tpl(inp)
    return (pct / Decimal("100")) * (aa16 + aa22)



def gasoil_AA29_storage_loss_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA29 (Storage loss tpl)

    Excel:
      AA29 = AA28/100 * (AA16 + AA18 + AA20 + AA22 + AA23 + AA25 + AA27 + AA31)

    Mappings:
      AA28 -> inp.storage_loss_pct (percent)
      AA23 -> inp.railage_chil_chpk_tpl (tpl) [user input]
      AA25 -> gasoil_AA25_railage_bt_ll_tpl(inp)
    """
    aa28 = _d(inp.storage_loss_pct)  # percent

    base = (
        gasoil_AA16_fob_tpl(inp)
        + gasoil_AA18_storage_loss_tpl(inp)
        + gasoil_AA20_handling_tpl(inp)
        + gasoil_AA22_rail_tpl(inp)
        + _d(inp.railage_chil_chpk_tpl)          # AA23
        + gasoil_AA25_railage_bt_ll_tpl(inp)     # AA25
        + gasoil_AA27_rail_loss_tpl(inp)
        + gasoil_AA31_handling2_tpl(inp)
    )

    return (aa28 / Decimal("100")) * base

def gasoil_AA38_broker_commission_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA38 (BROKER COMMISSION tpl)

    Formula:
      AA38 = AA33 * broker_commission_pct

    Where:
      broker_commission_pct is stored as a decimal
      e.g. 0.025 = 2.5%, 0 = not applicable
    """
    aa33 = _d(inp.road_tpl)
    pct = _d(inp.broker_commission_pct)
    return aa33 * pct

def gasoil_AA41_duty_tpl_calc(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA41 (DUTY tpl) — route-level calculated
    Formula: AA41 = 0.10 * AA44
    """
    aa44 = gasoil_AA44_iblc_llw_tpl(inp)
    return Decimal("0.10") * aa44


def gasoil_AA42_excise_duty_tpl_calc(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA42 (EXCISE DUTY tpl) — route-level calculated
    Formula: AA42 = 0.10 * (AA44 + AA41)
            = 0.11 * AA44
    """
    aa44 = gasoil_AA44_iblc_llw_tpl(inp)
    return Decimal("0.11") * aa44

def gasoil_AA39_git_ins_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA39 (GIT Ins tpl)

    Excel:
      AA39 = 0.35%*(...) + 0.14%*(AA41+AA42)

    AA41 = 0.10 * AA44
    AA42 = 0.11 * AA44
    => AA41+AA42 = 0.21 * AA44

    Since AA44 includes AA39, solve algebraically:
      AA44 = C + AA39   where C = AA44_partial (excluding AA39)
      AA39 = p1*B + p2*0.21*(C + AA39)
      AA39 = (p1*B + 0.21*p2*C) / (1 - 0.21*p2)
    """
    B = (
        gasoil_AA16_fob_tpl(inp)
        + gasoil_AA22_rail_tpl(inp)
        + _d(inp.railage_chil_chpk_tpl)      # AA23
        + gasoil_AA25_railage_bt_ll_tpl(inp) # AA25
        + gasoil_AA27_rail_loss_tpl(inp)
        + gasoil_AA20_handling_tpl(inp)
        + gasoil_AA31_handling2_tpl(inp)
        + gasoil_AA29_storage_loss_tpl(inp)
        + _d(inp.road_tpl)                   # AA33
        + _d(inp.clearing_handling_tpl)      # AA35
        + gasoil_AA38_broker_commission_tpl(inp)
        + gasoil_AA43_road_loss_tpl(inp)
    )

    p1 = _d(getattr(inp, "git_pct_main", None))
    p2 = _d(getattr(inp, "git_pct_tax", None))

    C = gasoil_AA44_iblc_llw_tpl_partial(inp)

    denom = (Decimal("1") - (Decimal("0.21") * p2))
    if denom == ZERO:
        return ZERO

    return (p1 * B + (Decimal("0.21") * p2 * C)) / denom

def gasoil_AA43_road_loss_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA43 (Road loss tpl)

    Excel:
      AA43 = AA40/100 * (AA16 + AA20 + AA31 + AA29 + AA33 + AA35 + AA38)

    Mappings:
      AA40 -> inp.road_loss_pct (percent, user input)
      AA33 -> inp.road_tpl (tpl, user input)
      AA35 -> inp.clearing_handling_tpl (tpl, user input)
      AA38 -> gasoil_AA38_broker_commission_tpl(inp)
    """
    aa40 = _d(inp.road_loss_pct)  # percent

    base = (
        gasoil_AA16_fob_tpl(inp)
        + gasoil_AA20_handling_tpl(inp)
        + gasoil_AA31_handling2_tpl(inp)
        + gasoil_AA29_storage_loss_tpl(inp)
        + _d(inp.road_tpl)                  # AA33
        + _d(inp.clearing_handling_tpl)     # AA35
        + gasoil_AA38_broker_commission_tpl(inp)
    )

    return (aa40 / Decimal("100")) * base

def gasoil_AA44_iblc_llw_tpl_partial(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA44 = AA16+AA18+AA20+AA22+AA23+AA25+AA27+AA29+AA31+AA33+AA35+AA38+AA39+AA43

    We implement a PARTIAL version first (same method as Petrol):
    - implemented: AA16, AA18, AA20, AA22, AA25, AA27, AA31
    - mapped inputs:
        AA23 (Railage Chil-Chpk tpl) -> railage_chil_chpk_tpl
        AA35 (Clearing Charge tpl)   -> clearing_handling_tpl
    - not yet implemented (treated as 0 for now): AA29, AA33, AA38, AA39, AA43
    """
    aa16 = gasoil_AA16_fob_tpl(inp)
    aa18 = gasoil_AA18_storage_loss_tpl(inp)
    aa20 = gasoil_AA20_handling_tpl(inp)
    aa22 = gasoil_AA22_rail_tpl(inp)
    aa23 = _d(inp.railage_chil_chpk_tpl)
    aa25 = gasoil_AA25_railage_bt_ll_tpl(inp)
    aa27 = gasoil_AA27_rail_loss_tpl(inp)
    aa31 = gasoil_AA31_handling2_tpl(inp)
    aa35 = _d(inp.clearing_handling_tpl)

    # full terms (now implemented)
    aa29 = gasoil_AA29_storage_loss_tpl(inp)
    aa33 = _d(inp.road_tpl)  # user input
    aa38 = gasoil_AA38_broker_commission_tpl(inp)
    aa43 = gasoil_AA43_road_loss_tpl(inp)

    return aa16 + aa18 + aa20 + aa22 + aa23 + aa25 + aa27 + aa29 + aa31 + aa33 + aa35 + aa38 + aa43

def gasoil_AA44_iblc_llw_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA44 (FULL IBLC LLW tpl)
    AA44 = AA44_partial + AA39
    """
    return gasoil_AA44_iblc_llw_tpl_partial(inp) + gasoil_AA39_git_ins_tpl(inp)

def gasoil_AA46_deemed_iblc_llw_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA46 (DEEMED IBLC LILONGWE tpl)

    Excel: AA46 = Z46 (user input)
    Mapping: inp.deemed_iblc_tpl
    """
    return _d(inp.deemed_iblc_tpl)


def gasoil_AA47_psf_revenue_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil AA47 (PSF REVENUE tpl)

    Excel: AA47 = AA46 - AA44
    """
    return gasoil_AA46_deemed_iblc_llw_tpl(inp) - gasoil_AA44_iblc_llw_tpl(inp)
