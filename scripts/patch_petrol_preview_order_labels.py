#!/usr/bin/env python3
from pathlib import Path
import re

VIEWS = Path("/opt/workflow/django/er_pricing/views.py")

NEW_BLOCK = r'''
    fn = {
        "fob_port_usd_mt":       ("FOB Port (USD/MT)",              f"{prefix}_AA10_fob_port_usd_mt"),
        "fob_tpl":               ("FOB (TPL)",                      f"{prefix}_AA16_fob_tpl"),

        "storage_loss_mbeya_tpl":("Storage loss (tpl)-Mbeya",       f"{prefix}_AA18_storage_loss_tpl"),
        "handling_tpl":          ("Handling (TPL) - Mbeya",         f"{prefix}_AA20_handling_tpl"),
        "rail_tpl":              ("Rail (TPL)",                     f"{prefix}_AA22_rail_tpl"),

        "railage_bt_ll_tpl":     ("Railage BT-LL (TPL)",            f"{prefix}_AA25_railage_bt_ll_tpl"),
        "rail_loss_tpl":         ("Rail Loss (TPL)",                f"{prefix}_AA27_rail_loss_tpl"),

        "storage_loss_other_tpl":("Storage loss (tpl) - Other",     f"{prefix}_AA29_storage_loss_tpl"),
        "handling_other_tpl":    ("Handling (TPL) - Other",         f"{prefix}_AA31_handling2_tpl"),

        "broker_commission_tpl": ("Broker Comm. (TPL)",             f"{prefix}_AA38_broker_commission_tpl"),
        "git_ins_tpl":           ("GIT/INS (TPL)",                  f"{prefix}_AA39_git_ins_tpl"),
        "road_loss_tpl":         ("Road Loss (TPL)",                f"{prefix}_AA43_road_loss_tpl"),
        "iblc_llw_tpl":          ("IBLC Lilongwe (TPL)",            f"{prefix}_AA44_iblc_llw_tpl"),
        "psf_revenue_tpl":       ("PSF Revenue (TPL)",              f"{prefix}_AA47_psf_revenue_tpl"),
    }

    # Fuel-specific overrides
    if kind == "petrol":
        fn["road_loss_tpl"] = ("Road Loss (TPL)", f"{prefix}_AA43_road_loss_tpl_partial")
        fn["iblc_llw_tpl"]  = ("IBLC Lilongwe (TPL)",  f"{prefix}_AA44_iblc_llw_tpl_partial")

    if kind == "gasoil":
        fn["iblc_llw_tpl"]  = ("IBLC Lilongwe (TPL)",  f"{prefix}_AA44_iblc_llw_tpl_partial")

    if kind == "kerosene":
        fn["storage_loss_other_tpl"] = ("Storage loss (tpl) - Other", f"{prefix}_AA29_storage_loss2_tpl")

    order = [
        "fob_port_usd_mt",
        "fob_tpl",
        "storage_loss_mbeya_tpl",
        "handling_tpl",
        "rail_tpl",
        "railage_bt_ll_tpl",
        "rail_loss_tpl",
        "storage_loss_other_tpl",
        "handling_other_tpl",
        "broker_commission_tpl",
        "git_ins_tpl",
        "road_loss_tpl",
        "iblc_llw_tpl",
        "psf_revenue_tpl",
    ]

    fields = [(k, fn[k][0], fn[k][1]) for k in order]
'''

def main():
    s = VIEWS.read_text(encoding="utf-8")

    pattern = re.compile(
        r"\n\s*fn\s*=\s*\{.*?\n\s*fields\s*=\s*\[\(k,\s*fn\[k\]\[0\],\s*fn\[k\]\[1\]\)\s*for\s*k\s*in\s*order\]\s*\n",
        re.S
    )

    m = pattern.search(s)
    if not m:
        raise SystemExit("ERROR: Could not find preview fn/order/fields block.")

    s2 = s[:m.start()] + "\n" + NEW_BLOCK.strip("\n") + "\n" + s[m.end():]
    VIEWS.write_text(s2, encoding="utf-8")
    print("OK: Petrol preview order + labels updated.")

if __name__ == "__main__":
    main()
