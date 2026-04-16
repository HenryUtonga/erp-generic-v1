from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/engine_buildup.py")
src = path.read_text()

old_import = "from decimal import Decimal, DivisionByZero, InvalidOperation\n"
new_import = "from decimal import Decimal, DivisionByZero, InvalidOperation, ROUND_HALF_UP\n"
if old_import in src and new_import not in src:
    src = src.replace(old_import, new_import, 1)

helper_anchor = """ZERO = Decimal("0")


def _d(x) -> Decimal:
"""
helper_block = """ZERO = Decimal("0")
AUTO_RURAL_PCT = Decimal("0.045")
AUTO_ROAD_PCT = Decimal("0.11")
AUTO_ROAD_FIXED_TAMBALA = Decimal("1500")
AUTO_LEVY_TOLERANCE = Decimal("0.000001")
AUTO_LEVY_MAX_ITERS = 100


def _round_nearest_whole(x: Decimal) -> Decimal:
    return _d(x).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _d(x) -> Decimal:
"""
if helper_anchor in src and "AUTO_RURAL_PCT" not in src:
    src = src.replace(helper_anchor, helper_block, 1)

old_func = """def compute_buildup_ac_chain(inp: BuildUpInputs) -> BuildUpOutputs:
    # AC15
    change = inp.actual_iblc - inp.deemed_iblc

    # AC28 = USER INPUT (IBLC Recovery) => stored in BuildUpUserInput.ac26
    iblc_recovery = inp.ac26

    # AC29 = AC28 / AC14 (percentage of recovery over actual IBLC)
    try:
        pct = (iblc_recovery / inp.actual_iblc) if inp.actual_iblc not in (None, ZERO) else ZERO
    except (DivisionByZero, InvalidOperation):
        pct = ZERO

    # AC31 = SUM(AC14, AC19:AC27) + AC28
    duty_free_price = (
        inp.actual_iblc
        + inp.ac19 + inp.ac20 + inp.ac21 + inp.ac22 + inp.ac23 + inp.ac24 + inp.ac25 + inp.ac27
        + iblc_recovery
    )

    # AC32 = AC14*0.1
    duty = inp.actual_iblc * Decimal("0.1")

    # AC33 = (AC14 + AC32)*0.1
    excise = (inp.actual_iblc + duty) * Decimal("0.1")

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

    return BuildUpOutputs(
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
"""
new_func = """def compute_buildup_ac_chain(inp: BuildUpInputs) -> BuildUpOutputs:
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
    road_levy = _d(inp.ac20)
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
        new_road_levy = (pump_price * AUTO_ROAD_PCT) + AUTO_ROAD_FIXED_TAMBALA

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
"""
if old_func in src:
    src = src.replace(old_func, new_func, 1)

old_build = """    out = compute_buildup_ac_chain(bi)

    # 4) persist FuelWeightedResult
"""
new_build = """    out = compute_buildup_ac_chain(bi)

    # Persist final ruling levies back to the run row.
    ui_row.ac20 = _d(getattr(out, "auto_ac20", ui_row.ac20))
    ui_row.ac22 = _d(getattr(out, "auto_ac22", ui_row.ac22))
    ui_row.save(update_fields=["ac20", "ac22"])

    # Refresh build inputs from final saved values for consistency.
    bi.ac20 = _d(ui_row.ac20)
    bi.ac22 = _d(ui_row.ac22)

    # 4) persist FuelWeightedResult
"""
if old_build in src:
    src = src.replace(old_build, new_build, 1)

old_round = """    pbr.pump_price_mwk_l_rounded10 = (
        (out.kwacha_per_litre / Decimal("10")).quantize(Decimal("1")) * Decimal("10")
    )
"""
new_round = """    pbr.pump_price_mwk_l_rounded10 = (
        (out.kwacha_per_litre / Decimal("10")).quantize(Decimal("1")) * Decimal("10")
    )
    pbr.pump_price_mwk_l = _d(getattr(out, "kwacha_per_litre_rounded", out.kwacha_per_litre))
"""
if old_round in src:
    src = src.replace(old_round, new_round, 1)

path.write_text(src)
print(f"Patched: {path}")
