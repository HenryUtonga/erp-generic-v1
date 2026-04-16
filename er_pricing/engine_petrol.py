from decimal import Decimal
from .models import RoutePricingInput

ZERO = Decimal("0")




def petrol_AA10_fob_port_usd_mt(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA10 = FOB (Port of Discharge) = SUM(AA8:AA9)
    Map:
      AA8 = Ex-Tank Margin (US$/MT)  -> inp.ex_tank_margin_usd_mt
      AA9 = Platt's (FOB Med) US$/MT -> inp.platts_fob_usd_mt
    """
    aa8 = inp.ex_tank_margin_usd_mt or ZERO
    aa9 = inp.platts_fob_usd_mt or ZERO
    return aa8 + aa9


def petrol_AA15_fob_usd_mt(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA15 = FOB US$/MT = AA10
    """
    return petrol_AA10_fob_port_usd_mt(inp)



def petrol_AA16_fob_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Implements Petrol sheet for one route column:
      AA9  = S9 (platts_fob_usd_mt)
      AA8  = 0 (not stored yet)
      AA10 = SUM(AA8:AA9) = AA8 + AA9
      AA15 = AA10
      AA11 = S11 (effective usd/mwk rate) = usd_mwk_rate * finance_factor
      AA12 = density
      AA16 = AA15 * AA12 * AA11 / 1000 * 100
    Returns FOB (tpl) as Decimal.
    """
    aa15 = petrol_AA15_fob_usd_mt(inp)


    aa11 = (inp.usd_mwk_rate or ZERO) * (inp.finance_factor or Decimal("1"))
    aa12 = inp.density or ZERO

    # keep exact Decimal math; caller can round/display
    aa16 = aa15 * aa12 * aa11 / Decimal("1000") * Decimal("100")
    return aa16
def petrol_AA18_storage_loss_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA18 (Storage loss tpl)

    Excel: AA18 = AA17/100 * AA16

    Mapping:
      AA17 -> inp.storage_loss_mbeya_pct (percent, negotiated)
    """
    aa16 = petrol_AA16_fob_tpl(inp)
    aa17 = inp.storage_loss_mbeya_pct or ZERO  # percent (AA17)
    return (aa17 / Decimal("100")) * aa16

def petrol_AA20_handling_tpl(inp: RoutePricingInput) -> Decimal:
    aa11 = (inp.usd_mwk_rate or ZERO) * (inp.finance_factor or Decimal("1"))
    aa19 = inp.handling_usd_m3 or ZERO
    return aa19 * aa11 * Decimal("0.1")

def petrol_AA31_handling2_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Excel Petrol (correct):
      AA31 = AA30 * AA12 * AA11 / 1000 * 100

    Mapping:
      AA30 -> inp.handling_other_usd_m3
      AA12 -> inp.density
      AA11 -> (inp.usd_mwk_rate * inp.finance_factor)
    """
    aa11 = (inp.usd_mwk_rate or ZERO) * (inp.finance_factor or Decimal("1"))
    if aa11 == 0:
        return ZERO

    aa30 = inp.handling_other_usd_m3 or ZERO
    aa12 = inp.density or ZERO

    return aa30 * aa12 * aa11 / Decimal("1000") * Decimal("100")

def petrol_AA22_rail_tpl(inp: RoutePricingInput) -> Decimal:
    aa11 = (inp.usd_mwk_rate or ZERO) * (inp.finance_factor or Decimal("1"))
    aa12 = inp.density or ZERO
    aa21 = inp.rail_usd_tonne or ZERO
    return aa21 * aa12 * aa11 / Decimal("1000") * Decimal("100")

def petrol_AA27_rail_loss_tpl(inp: RoutePricingInput) -> Decimal:
    aa16 = petrol_AA16_fob_tpl(inp)
    aa22 = petrol_AA22_rail_tpl(inp)
    aa26 = inp.rail_loss_pct or ZERO  # percent
    return (aa26 / Decimal("100")) * (aa16 + aa22)
def petrol_AA33_road_tpl(inp: RoutePricingInput) -> Decimal:
    return inp.road_tpl or ZERO

def petrol_AA38_broker_commission_tpl(inp: RoutePricingInput) -> Decimal:
    aa33 = petrol_AA33_road_tpl(inp)
    pct = inp.broker_commission_pct or ZERO
    return aa33 * pct

def petrol_AA44_iblc_llw_tpl_partial(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA44 (IBLC Lilongwe tpl) — SOLVED (non-recursive)

    Excel (Petrol):
      AA44 = AA16+AA18+AA20+AA22+AA23+AA25+AA27+AA29+AA31+AA33+AA35+AA38+AA39+AA43

    But AA39 includes: 0.14%*(AA41+AA42) and AA41/AA42 depend on AA44.
    To avoid recursion, solve:

      AA41 = 0.10 * AA44
      AA42 = 0.10 * (AA44 + AA41) = 0.11 * AA44
      (AA41 + AA42) = 0.21 * AA44

      AA39 = p1*B + p2*(AA41+AA42) = p1*B + p2*0.21*AA44

      AA44 = C + AA39
          = C + p1*B + p2*0.21*AA44
      => AA44 * (1 - 0.21*p2) = C + p1*B
      => AA44 = (C + p1*B) / (1 - 0.21*p2)

    Where:
      C = AA16+AA18+AA20+AA22+AA23+AA25+AA27+AA29+AA31+AA33+AA35+AA38+AA43   (NO AA39)
      B = AA16+AA22+AA23+AA25+AA27+AA20+AA31+AA29+AA33+AA35+AA38+AA43        (base used in AA39 first term)
      p1 = inp.git_pct_main (e.g. 0.0035)
      p2 = inp.git_pct_tax  (e.g. 0.0014)
    """

    aa16 = petrol_AA16_fob_tpl(inp)
    aa18 = petrol_AA18_storage_loss_tpl(inp)
    aa20 = petrol_AA20_handling_tpl(inp)
    aa22 = petrol_AA22_rail_tpl(inp)
    aa23 = inp.railage_chil_chpk_tpl or ZERO
    aa25 = petrol_AA25_railage_bt_ll_tpl(inp)
    aa27 = petrol_AA27_rail_loss_tpl(inp)
    aa29 = petrol_AA29_storage_loss_tpl(inp)
    aa31 = petrol_AA31_handling2_tpl(inp)
    aa33 = petrol_AA33_road_tpl(inp)
    aa35 = inp.clearing_handling_tpl or ZERO
    aa38 = petrol_AA38_broker_commission_tpl(inp)
    aa43 = petrol_AA43_road_loss_tpl_partial(inp)

    # C: AA44 without AA39
    C = aa16 + aa18 + aa20 + aa22 + aa23 + aa25 + aa27 + aa29 + aa31 + aa33 + aa35 + aa38 + aa43

    # B: base used in AA39 first term (0.35% * (...))
    B = aa16 + aa22 + aa23 + aa25 + aa27 + aa20 + aa31 + aa29 + aa33 + aa35 + aa38 + aa43

    p1 = inp.git_pct_main or ZERO   # already decimal e.g. 0.0035
    p2 = inp.git_pct_tax or ZERO    # already decimal e.g. 0.0014

    denom = Decimal("1") - (Decimal("0.21") * p2)
    if denom == 0:
        # extremely unlikely unless p2 is insane; fail safe:
        return C + (p1 * B)

    return (C + (p1 * B)) / denom

def petrol_AA44_iblc_llw_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA44 (FULL IBLC LLW tpl)

    NOTE:
    - Our algebraic solver lives in petrol_AA44_iblc_llw_tpl_partial().
    - Despite the name "_partial", it returns the FULL AA44 (includes AA39 effect).
    - This wrapper exists so other formulas (AA41/AA42/AA47/preview) can call a stable "full AA44".
    """
    return petrol_AA44_iblc_llw_tpl_partial(inp)

def petrol_AA41_duty_tpl_calc(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA41 (DUTY tpl) — route-level calculated
    Formula: AA41 = 0.10 * AA44
    """
    aa44 = petrol_AA44_iblc_llw_tpl(inp)
    return Decimal("0.10") * aa44


def petrol_AA42_excise_duty_tpl_calc(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA42 (EXCISE DUTY tpl) — route-level calculated
    Formula: AA42 = 0.10 * (AA44 + AA41)
            = 0.10 * (AA44 + 0.10*AA44)
            = 0.11 * AA44
    """
    aa44 = petrol_AA44_iblc_llw_tpl(inp)
    return Decimal("0.11") * aa44

def petrol_AA43_road_loss_tpl_partial(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA43 (Road loss tpl)

    Excel (Petrol):
      AA43 = AA40/100 * (AA16 + AA20 + AA31 + AA29 + AA33 + AA35 + AA38)

    Mappings:
      AA40 -> inp.road_loss_pct (percent)
      AA35 -> inp.clearing_handling_tpl (tpl)
      AA31 -> petrol_AA31_handling2_tpl(inp)
    """
    aa40 = inp.road_loss_pct or ZERO  # percent

    base = (
        petrol_AA16_fob_tpl(inp)
        + petrol_AA20_handling_tpl(inp)
        + petrol_AA31_handling2_tpl(inp)
        + petrol_AA29_storage_loss_tpl(inp)
        + petrol_AA33_road_tpl(inp)
        + (inp.clearing_handling_tpl or ZERO)  # AA35
        + petrol_AA38_broker_commission_tpl(inp)
    )

    return (aa40 / Decimal("100")) * base


def petrol_AA25_railage_bt_ll_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA25 (Railage BT-LL tpl)

    Excel:
      AA25 = AA24 * AA12 / 1000 * 100

    Mapping:
      AA24 -> inp.railage_bt_ll_mk_tonne   (MK/tonne)
      AA12 -> inp.density
    """
    aa24 = inp.railage_bt_ll_mk_tonne or ZERO
    aa12 = inp.density or ZERO
    return aa24 * aa12 / Decimal("1000") * Decimal("100")

def petrol_AA29_storage_loss_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA29 (Storage loss tpl)
    Excel:
      AA29 = AA28/100 * (AA16+AA18+AA20+AA22+AA23+AA25+AA27+AA31)

    Mapping:
      AA28 -> inp.storage_loss_pct (percent)
      AA23 -> inp.railage_chil_chpk_tpl
      AA25 -> petrol_AA25_railage_bt_ll_tpl(inp)
      AA31 -> petrol_AA31_handling2_tpl(inp)
    """
    aa28 = inp.storage_loss_pct or ZERO  # percent
    base = (
        petrol_AA16_fob_tpl(inp)
        + petrol_AA18_storage_loss_tpl(inp)
        + petrol_AA20_handling_tpl(inp)
        + petrol_AA22_rail_tpl(inp)
        + (inp.railage_chil_chpk_tpl or ZERO)  # AA23
        + petrol_AA25_railage_bt_ll_tpl(inp)
        + petrol_AA27_rail_loss_tpl(inp)
        + petrol_AA31_handling2_tpl(inp)
    )
    return (aa28 / Decimal("100")) * base

def petrol_AA39_git_ins_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA39 (GIT Ins (tpl))

    Excel (Petrol):
      AA39 = 0.35%*(AA16+AA22+AA23+AA25+AA27+AA20+AA31+AA29+AA33+AA35+AA38+AA43)
           + 0.14%*(AA41+AA42)

    Current implementation status:
      - We compute: AA16, AA20, AA22, AA27, AA29, AA31, AA33, AA38, AA43(partial)
      - We take as inputs from RoutePricingInput:
          AA23 -> railage_chil_chpk_tpl
          AA35 -> clearing_handling_tpl
          AA41 -> duty_tpl
          AA42 -> excise_duty_tpl
      - AA25 treated as 0 for now (until implemented)
    """
    base_035 = (
        petrol_AA16_fob_tpl(inp)
        + petrol_AA22_rail_tpl(inp)
        + (inp.railage_chil_chpk_tpl or ZERO)     # AA23
        + petrol_AA25_railage_bt_ll_tpl(inp)       # AA25
        + petrol_AA27_rail_loss_tpl(inp)
        + petrol_AA20_handling_tpl(inp)
        + petrol_AA29_storage_loss_tpl(inp)
        + petrol_AA33_road_tpl(inp)
        + (inp.clearing_handling_tpl or ZERO)     # AA35
        + petrol_AA38_broker_commission_tpl(inp)
        + petrol_AA43_road_loss_tpl_partial(inp)
    )

    # AA31 exists in our system as the “second handling tpl” from road_forex_usd_m3 (already implemented elsewhere)
    # If you already have petrol_AA31_handling2_tpl(), we should call it instead later.
    # For now we treat AA31 as 0 unless you confirm AA31 mapping.
    aa31 = petrol_AA31_handling2_tpl(inp)
    base_035 = base_035 + aa31
    pct1 = (inp.git_pct_main or ZERO)
    pct2 = (inp.git_pct_tax or ZERO)
    base_014 = petrol_AA41_duty_tpl_calc(inp) + petrol_AA42_excise_duty_tpl_calc(inp)
    return (pct1 * base_035) + (pct2 * base_014)


def petrol_AA46_deemed_iblc_llw_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA46 (DEEMED IBLC LILONGWE tpl)

    Excel: AA46 = W46 (i.e., user input / external value)
    Mapping in our DB: inp.deemed_iblc_tpl
    """
    return inp.deemed_iblc_tpl or ZERO


def petrol_AA47_psf_revenue_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Petrol AA47 (PSF REVENUE tpl)

    Excel: AA47 = AA46 - AA44
    """
    return petrol_AA46_deemed_iblc_llw_tpl(inp) - petrol_AA44_iblc_llw_tpl(inp)
