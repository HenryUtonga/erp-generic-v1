from decimal import Decimal
from types import SimpleNamespace

from er_pricing.engine_petrol import (
    petrol_AA16_fob_tpl,
    petrol_AA18_storage_loss_tpl,
    petrol_AA20_handling_tpl,
    petrol_AA22_rail_tpl,
    petrol_AA25_railage_bt_ll_tpl,
    petrol_AA27_rail_loss_tpl,
    petrol_AA29_storage_loss_tpl,
    petrol_AA31_handling2_tpl,
    petrol_AA33_road_tpl,
    petrol_AA38_broker_commission_tpl,
    petrol_AA39_git_ins_tpl,
    petrol_AA43_road_loss_tpl_partial,
    petrol_AA44_iblc_llw_tpl_partial,
    petrol_AA47_psf_revenue_tpl,
)

def D(x: str) -> Decimal:
    return Decimal(x.replace(",", "").strip())

def main():
    # ============================================================
    # SOURCE OF TRUTH: Augusta • NAC-BT • all rail (from your image)
    # ============================================================
    inp = SimpleNamespace(
        ex_tank_margin_usd_mt=D("229.05"),
        platts_fob_usd_mt=D("739.45"),

        usd_mwk_rate=D("1036.2494"),
        finance_factor=D("1"),
        density=D("0.7400"),

        storage_loss_pct=D("0.0000"),

        handling_usd_m3=D("0.0000"),
        road_forex_usd_m3=D("0.0000"),

        rail_usd_tonne=D("76.5000"),
        rail_loss_pct=D("1.0000"),

        railage_chil_chpk_tpl=D("0.0000"),
        railage_bt_ll_mk_tonne=D("0.0000"),

        road_tpl=D("0.0000"),
        clearing_handling_tpl=D("0.0000"),
        road_loss_pct=D("0.0000"),

        duty_tpl=D("4466.6800"),
        excise_duty_tpl=D("4913.3400"),

        deemed_iblc_tpl=D("98390.4008"),
    )

    # Expected CSV outputs (from your image)
    csv = {
        "AA16": D("74266.9582"),     # FOB (tpl)
        "AA22": D("5866.21"),        # RAIL (tpl)
        "AA27": D("801.3317"),       # Rail loss (tpl)
        "AA39": D("296.4028"),       # GIT Ins (tpl)
        "AA44": D("81230.9005"),     # IBLC (AA44)
        "AA46": D("98390.4008"),     # deemed
        "AA47": D("17159.5003"),     # PSF (AA47)
    }

    calc = {
        "AA16": petrol_AA16_fob_tpl(inp),
        "AA18": petrol_AA18_storage_loss_tpl(inp),
        "AA20": petrol_AA20_handling_tpl(inp),
        "AA22": petrol_AA22_rail_tpl(inp),
        "AA25": petrol_AA25_railage_bt_ll_tpl(inp),
        "AA27": petrol_AA27_rail_loss_tpl(inp),
        "AA29": petrol_AA29_storage_loss_tpl(inp),
        "AA31": petrol_AA31_handling2_tpl(inp),
        "AA33": petrol_AA33_road_tpl(inp),
        "AA38": petrol_AA38_broker_commission_tpl(inp),
        "AA39": petrol_AA39_git_ins_tpl(inp),
        "AA43": petrol_AA43_road_loss_tpl_partial(inp),
        "AA44": petrol_AA44_iblc_llw_tpl_partial(inp),
        "AA46": inp.deemed_iblc_tpl,
        "AA47": petrol_AA47_psf_revenue_tpl(inp),
    }

    print("\n--- ENGINE vs CSV (Augusta • NAC-BT • all rail) ---")
    for k in ["AA16","AA22","AA27","AA39","AA44","AA46","AA47"]:
        eng = calc[k]
        truth = csv[k]
        diff = eng - truth
        print(f"{k}: engine={eng} | csv={truth} | diff={diff}")

    print("\n--- EXTRA (engine internal components) ---")
    for k in ["AA18","AA20","AA25","AA29","AA31","AA33","AA38","AA43"]:
        print(f"{k}: {calc[k]}")

if __name__ == "__main__":
    main()