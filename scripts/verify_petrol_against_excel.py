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
    return Decimal(x)

def main():
    # ============================================================
    # SOURCE OF TRUTH: Extracted from your uploaded Petrol CSV
    # Column: BPSA • DAR-Mbya
    # ============================================================
    inp = SimpleNamespace(
        # AA8 + AA9
        ex_tank_margin_usd_mt=D("62.45"),
        platts_fob_usd_mt=D("535.80"),

        # AA11 and AA12
        usd_mwk_rate=D("142.1894"),
        finance_factor=D("1"),
        density=D("0.7400"),

        # Percent losses
        storage_loss_pct=D("0.5000"),
        rail_loss_pct=D("0.5000"),
        road_loss_pct=D("0.5000"),

        # Costs
        handling_usd_m3=D("6.0000"),
        rail_usd_tonne=D("43.5000"),
        road_forex_usd_m3=D("0"),
        road_tpl=D("1030.0000"),
        clearing_handling_tpl=D("18.2143"),

        # Other inputs referenced in AA39
        railage_chil_chpk_tpl=D("0"),
        railage_bt_ll_mk_tonne=D("0"),
        duty_tpl=D("602.4600"),
        excise_duty_tpl=D("1921.8300"),

        # Deemed IBLC (AA46) used for AA47
        deemed_iblc_tpl=D("6024.5500"),
    )

    # CSV expected outputs
    csv = {
        "AA16": D("6294.7965"),
        "AA20": D("85.3136"),
        "AA22": D("457.7077"),
        "AA27": D("34.1891"),
        "AA29": D("34.3956"),
        "AA31": D("7.1095"),
        "AA33": D("1030.0000"),
        "AA35": D("18.2143"),
        "AA38": D("10.3000"),
        "AA39": D("31.5670"),
        "AA43": D("37.4006"),
        "AA44": D("8040.9940"),
        "AA47": D("-2016.4440"),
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
        "AA47": petrol_AA47_psf_revenue_tpl(inp),
    }

    keys = ["AA16","AA20","AA22","AA27","AA29","AA31","AA33","AA38","AA39","AA43","AA44","AA47"]

    print("\n--- ENGINE vs CSV (BPSA • DAR-Mbya) ---")
    for k in keys:
        eng = calc[k]
        truth = csv[k]
        diff = eng - truth
        print(f"{k}: engine={eng} | csv={truth} | diff={diff}")

    print("\nNote: If diffs are non-zero, we will adjust the engine formula mapping accordingly.\n")

if __name__ == "__main__":
    main()