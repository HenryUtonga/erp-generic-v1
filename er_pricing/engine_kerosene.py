from decimal import Decimal
from .models import RoutePricingInput

ZERO = Decimal("0")




# ============================================================
# CORE BASE VALUES
# ============================================================

def kerosene_AA10_fob_port_usd_mt(inp: RoutePricingInput) -> Decimal:
    """
    AA10 = FOB (Port of Discharge) = AA8 + AA9
    AA8 -> ex_tank_margin_usd_mt
    AA9 -> platts_fob_usd_mt
    """
    return (inp.ex_tank_margin_usd_mt or ZERO) + (inp.platts_fob_usd_mt or ZERO)


def kerosene_AA11_effective_rate(inp: RoutePricingInput) -> Decimal:
    """
    AA11 = usd_mwk_rate * finance_factor
    """
    return (inp.usd_mwk_rate or ZERO) * (inp.finance_factor or Decimal("1"))


def kerosene_AA12_density(inp: RoutePricingInput) -> Decimal:
    """
    AA12 = Density
    """
    return inp.density or ZERO


def kerosene_AA15_fob_usd_mt(inp: RoutePricingInput) -> Decimal:
    """
    AA15 = AA10
    """
    return kerosene_AA10_fob_port_usd_mt(inp)


def kerosene_AA16_fob_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA16 = AA15 * AA12 * AA11 / 1000 * 100
    """
    return (
        kerosene_AA15_fob_usd_mt(inp)
        * kerosene_AA12_density(inp)
        * kerosene_AA11_effective_rate(inp)
        / Decimal("1000")
        * Decimal("100")
    )


# ============================================================
# LOSSES & HANDLING
# ============================================================

def kerosene_AA18_storage_loss_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA18 = AA17/100 * AA16
    """
    return (inp.storage_loss_mbeya_pct or ZERO) / Decimal("100") * kerosene_AA16_fob_tpl(inp)


def kerosene_AA20_handling_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA20 = handling_usd_m3 * AA11 * 0.1
    """
    return (inp.handling_usd_m3 or ZERO) * kerosene_AA11_effective_rate(inp) * Decimal("0.1")


def kerosene_AA22_rail_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA22 = rail_usd_tonne * AA12 * AA11 / 1000 * 100
    """
    return (
        (inp.rail_usd_tonne or ZERO)
        * kerosene_AA12_density(inp)
        * kerosene_AA11_effective_rate(inp)
        / Decimal("1000")
        * Decimal("100")
    )


def kerosene_AA23_railage_chil_chpk_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA23 = railage_chil_chpk_tpl (input)
    """
    return inp.railage_chil_chpk_tpl or ZERO


def kerosene_AA25_railage_bt_ll_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA25 = railage_bt_ll_mk_tonne * AA12 / 1000 * 100
    """
    return (
        (inp.railage_bt_ll_mk_tonne or ZERO)
        * kerosene_AA12_density(inp)
        / Decimal("1000")
        * Decimal("100")
    )


def kerosene_AA27_rail_loss_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA27 = rail_loss_pct/100 * (AA16 + AA22)
    """
    base = kerosene_AA16_fob_tpl(inp) + kerosene_AA22_rail_tpl(inp)
    return (inp.rail_loss_pct or ZERO) / Decimal("100") * base


def kerosene_AA31_handling2_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Excel:
    AA31 = handling_other_usd_m3 * AA12 * AA11 / 1000 * 100
    """
    c30 = inp.handling_other_usd_m3 or ZERO
    c12 = kerosene_AA12_density(inp)
    c11 = kerosene_AA11_effective_rate(inp)

    if c11 == ZERO:
        return ZERO

    return c30 * c12 * c11 / Decimal("1000") * Decimal("100")


def kerosene_AA29_storage_loss2_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA29 = z28_pct/100 * (AA16+AA18+AA20+AA22+AA23+AA25+AA27+AA31)
    """
    base = (
        kerosene_AA16_fob_tpl(inp)
        + kerosene_AA18_storage_loss_tpl(inp)
        + kerosene_AA20_handling_tpl(inp)
        + kerosene_AA22_rail_tpl(inp)
        + kerosene_AA23_railage_chil_chpk_tpl(inp)
        + kerosene_AA25_railage_bt_ll_tpl(inp)
        + kerosene_AA27_rail_loss_tpl(inp)
        + kerosene_AA31_handling2_tpl(inp)
    )
    return (inp.z28_pct or ZERO) / Decimal("100") * base


# ============================================================
# ROAD + BROKER
# ============================================================

def kerosene_AA33_road_tpl(inp: RoutePricingInput) -> Decimal:
    return inp.road_tpl or ZERO


def kerosene_AA35_constant_tpl() -> Decimal:
    """
    Excel constant:
    7500/35000 + 18 + 0.54
    """
    return (Decimal("7500") / Decimal("35000")) + Decimal("18") + Decimal("0.54")

def kerosene_AA38_broker_commission_tpl(inp: RoutePricingInput) -> Decimal:
    pct = inp.broker_commission_pct or ZERO
    return kerosene_AA33_road_tpl(inp) * pct

def kerosene_AA43_road_loss_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA43 = road_loss_pct/100*(AA16+AA20+AA31+AA29+AA33+AA35+AA38)
    """
    base = (
        kerosene_AA16_fob_tpl(inp)
        + kerosene_AA20_handling_tpl(inp)
        + kerosene_AA31_handling2_tpl(inp)
        + kerosene_AA29_storage_loss2_tpl(inp)
        + kerosene_AA33_road_tpl(inp)
        + kerosene_AA35_constant_tpl()
        + kerosene_AA38_broker_commission_tpl(inp)
    )
    return (inp.road_loss_pct or ZERO) / Decimal("100") * base


def kerosene_AA39_git_ins_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA39 = 0.35%*(...) + 0.14%*(AA41+AA42)

    Where:
      AA41 = 0.10 * AA44
      AA42 = 0.10 * (AA44 + AA41) = 0.11 * AA44

      Therefore:
        AA41 + AA42 = 0.21 * AA44

    Since AA44 itself includes AA39 we solve algebraically:

        AA44 = AA44_partial + AA39

        AA39 = p1*B + p2*0.21*(AA44_partial + AA39)

        AA39 * (1 - 0.21*p2) = p1*B + 0.21*p2*C

        AA39 = (p1*B + 0.21*p2*C) / (1 - 0.21*p2)

    where:
        B = part1_base
        C = AA44_partial
    """

    part1_base = (
        kerosene_AA16_fob_tpl(inp)
        + kerosene_AA22_rail_tpl(inp)
        + kerosene_AA23_railage_chil_chpk_tpl(inp)
        + kerosene_AA25_railage_bt_ll_tpl(inp)
        + kerosene_AA27_rail_loss_tpl(inp)
        + kerosene_AA20_handling_tpl(inp)
        + kerosene_AA31_handling2_tpl(inp)
        + kerosene_AA29_storage_loss2_tpl(inp)
        + kerosene_AA33_road_tpl(inp)
        + kerosene_AA35_constant_tpl()
        + kerosene_AA38_broker_commission_tpl(inp)
        + kerosene_AA43_road_loss_tpl(inp)
    )

    pct1 = (inp.git_pct_main or ZERO)   # 0.0035
    pct2 = (inp.git_pct_tax or ZERO)    # 0.0014

    B = part1_base
    C = kerosene_AA44_iblc_llw_tpl_partial(inp)

    denom = (Decimal("1") - (Decimal("0.21") * pct2))

    if denom == ZERO:
        return ZERO

    return (pct1 * B + (Decimal("0.21") * pct2 * C)) / denom

def kerosene_AA41_duty_tpl_calc(inp: RoutePricingInput) -> Decimal:
    """
    Kerosene AA41 (DUTY tpl) — route-level calculated
    Formula: AA41 = 0.10 * AA44
    """
    aa44 = kerosene_AA44_iblc_llw_tpl(inp)
    return Decimal("0.10") * aa44


def kerosene_AA42_excise_duty_tpl_calc(inp: RoutePricingInput) -> Decimal:
    """
    Kerosene AA42 (EXCISE DUTY tpl) — route-level calculated
    Formula: AA42 = 0.10 * (AA44 + AA41)
            = 0.10 * (AA44 + 0.10*AA44)
            = 0.11 * AA44
    """
    aa44 = kerosene_AA44_iblc_llw_tpl(inp)
    return Decimal("0.11") * aa44

def kerosene_AA44_iblc_llw_tpl_partial(inp: RoutePricingInput) -> Decimal:
    """
    Kerosene AA44 partial — excludes AA39 to avoid circular references
    AA44 = AA16+AA18+AA20+AA22+AA23+AA25+AA27+AA29+AA31+AA33+AA35+AA38+AA39+AA43
    Partial excludes AA39 (GIT Ins).
    """
    return (
        kerosene_AA16_fob_tpl(inp)
        + kerosene_AA18_storage_loss_tpl(inp)
        + kerosene_AA20_handling_tpl(inp)
        + kerosene_AA22_rail_tpl(inp)
        + kerosene_AA23_railage_chil_chpk_tpl(inp)
        + kerosene_AA25_railage_bt_ll_tpl(inp)
        + kerosene_AA27_rail_loss_tpl(inp)
        + kerosene_AA29_storage_loss2_tpl(inp)
        + kerosene_AA31_handling2_tpl(inp)
        + kerosene_AA33_road_tpl(inp)
        + kerosene_AA35_constant_tpl()
        + kerosene_AA38_broker_commission_tpl(inp)
        + kerosene_AA43_road_loss_tpl(inp)
    )

# ============================================================
# FINAL IBLC
# ============================================================

def kerosene_AA44_iblc_llw_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA44 = AA16+AA18+AA20+AA22+AA23+AA25+AA27+AA29+AA31+AA33+AA35+AA38+AA39+AA43
    """
    return (
        kerosene_AA16_fob_tpl(inp)
        + kerosene_AA18_storage_loss_tpl(inp)
        + kerosene_AA20_handling_tpl(inp)
        + kerosene_AA22_rail_tpl(inp)
        + kerosene_AA23_railage_chil_chpk_tpl(inp)
        + kerosene_AA25_railage_bt_ll_tpl(inp)
        + kerosene_AA27_rail_loss_tpl(inp)
        + kerosene_AA29_storage_loss2_tpl(inp)
        + kerosene_AA31_handling2_tpl(inp)
        + kerosene_AA33_road_tpl(inp)
        + kerosene_AA35_constant_tpl()
        + kerosene_AA38_broker_commission_tpl(inp)
        + kerosene_AA39_git_ins_tpl(inp)
        + kerosene_AA43_road_loss_tpl(inp)
    )


def kerosene_AA46_deemed_iblc_llw_tpl(inp: RoutePricingInput) -> Decimal:
    return inp.deemed_iblc_tpl or ZERO


def kerosene_AA47_psf_revenue_tpl(inp: RoutePricingInput) -> Decimal:
    return kerosene_AA46_deemed_iblc_llw_tpl(inp) - kerosene_AA44_iblc_llw_tpl(inp)
