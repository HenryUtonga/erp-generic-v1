from pathlib import Path

files = [
    Path("/opt/workflow/django/er_pricing/engine_petrol.py"),
    Path("/opt/workflow/django/er_pricing/engine_gasoil.py"),
    Path("/opt/workflow/django/er_pricing/engine_kerosene.py"),
]

replacements = {
    "/opt/workflow/django/er_pricing/engine_petrol.py": [
        (
            '''def petrol_AA31_handling2_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Excel Petrol (correct):
      AA31 = AA30 * AA12 / AA11 / 1000 * 100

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

    return aa30 * aa12 / aa11 / Decimal("1000") * Decimal("100")''',
            '''def petrol_AA31_handling2_tpl(inp: RoutePricingInput) -> Decimal:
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

    return aa30 * aa12 * aa11 / Decimal("1000") * Decimal("100")''',
        ),
    ],
    "/opt/workflow/django/er_pricing/engine_gasoil.py": [
        (
            '''def gasoil_AA31_handling2_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Gasoil:
    AA31 = AA30 * AA11 * 0.1
    AA30 is another US$/M3-type input in the sheet.
    If you have a dedicated field like aa30_usd_m3, we can switch to it later.
    For now we map it to handling_other_usd_m3 (Other handling US$/m3).
    """
    aa11 = gasoil_AA11_effective_rate(inp)
    usd_m3 = _d(inp.handling_other_usd_m3)
    return usd_m3 * aa11 * Decimal("0.1")''',
            '''def gasoil_AA31_handling2_tpl(inp: RoutePricingInput) -> Decimal:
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
    return usd_m3 * aa12 * aa11 / Decimal("1000") * Decimal("100")''',
        ),
    ],
    "/opt/workflow/django/er_pricing/engine_kerosene.py": [
        (
            '''def kerosene_AA31_handling2_tpl(inp: RoutePricingInput) -> Decimal:
    """
    AA31 = handling_other_usd_m3 * AA12 / AA11 / 1000 * 100
    """
    c30 = inp.handling_other_usd_m3 or ZERO
    c12 = kerosene_AA12_density(inp)
    c11 = kerosene_AA11_effective_rate(inp)

    if c11 == ZERO:
        return ZERO

    return c30 * c12 / c11 / Decimal("1000") * Decimal("100")''',
            '''def kerosene_AA31_handling2_tpl(inp: RoutePricingInput) -> Decimal:
    """
    Excel:
    AA31 = handling_other_usd_m3 * AA12 * AA11 / 1000 * 100
    """
    c30 = inp.handling_other_usd_m3 or ZERO
    c12 = kerosene_AA12_density(inp)
    c11 = kerosene_AA11_effective_rate(inp)

    if c11 == ZERO:
        return ZERO

    return c30 * c12 * c11 / Decimal("1000") * Decimal("100")''',
        ),
    ],
}

for path in files:
    text = path.read_text(encoding="utf-8")
    original = text
    for old, new in replacements[str(path)]:
        if old not in text:
            raise SystemExit(f"Expected block not found in {path}")
        text = text.replace(old, new, 1)
    if text != original:
        backup = path.with_name(path.name + ".bak_fix_handling_other")
        if not backup.exists():
            backup.write_text(original, encoding="utf-8")
        path.write_text(text, encoding="utf-8")
        print(f"Patched: {path}")
    else:
        print(f"No change: {path}")
