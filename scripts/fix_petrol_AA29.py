#!/usr/bin/env python3
from pathlib import Path
import re

ENGINE_PATH = Path("/opt/workflow/django/er_pricing/engine_petrol.py")

def main():
    text = ENGINE_PATH.read_text(encoding="utf-8")

    pattern = re.compile(
        r"def petrol_AA29_storage_loss_tpl\(inp: RoutePricingInput\) -> Decimal:\n"
        r"(?:.*\n)*?"
        r"\s*return \(aa28 / Decimal\(\"100\"\)\) \* base\n",
        re.MULTILINE
    )

    replacement = (
        "def petrol_AA29_storage_loss_tpl(inp: RoutePricingInput) -> Decimal:\n"
        "    \"\"\"\n"
        "    Petrol AA29 (Storage loss tpl)\n"
        "    Excel:\n"
        "      AA29 = AA28/100 * (AA16+AA18+AA20+AA22+AA23+AA25+AA27+AA31)\n"
        "\n"
        "    Mapping:\n"
        "      AA28 -> inp.storage_loss_pct (percent)\n"
        "      AA23 -> inp.railage_chil_chpk_tpl\n"
        "      AA25 -> petrol_AA25_railage_bt_ll_tpl(inp)\n"
        "      AA31 -> petrol_AA31_handling2_tpl(inp)\n"
        "    \"\"\"\n"
        "    aa28 = inp.storage_loss_pct or ZERO  # percent\n"
        "    base = (\n"
        "        petrol_AA16_fob_tpl(inp)\n"
        "        + petrol_AA18_storage_loss_tpl(inp)\n"
        "        + petrol_AA20_handling_tpl(inp)\n"
        "        + petrol_AA22_rail_tpl(inp)\n"
        "        + (inp.railage_chil_chpk_tpl or ZERO)  # AA23\n"
        "        + petrol_AA25_railage_bt_ll_tpl(inp)\n"
        "        + petrol_AA27_rail_loss_tpl(inp)\n"
        "        + petrol_AA31_handling2_tpl(inp)\n"
        "    )\n"
        "    return (aa28 / Decimal(\"100\")) * base\n"
    )

    new_text, n = pattern.subn(replacement, text, count=1)

    if n != 1:
        raise SystemExit(f"ERROR: Expected to replace 1 AA29 function block, replaced {n} blocks. Aborting.")

    ENGINE_PATH.write_text(new_text, encoding="utf-8")
    print("OK: Updated petrol_AA29_storage_loss_tpl to match docstring.")

if __name__ == "__main__":
    main()
