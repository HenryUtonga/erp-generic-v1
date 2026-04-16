from pathlib import Path

TARGET = Path("er_pricing/engine_buildup.py")
s = TARGET.read_text()

old_block = """    prev = _previous_run(run)
    deemed_iblc = ZERO
    if prev:
        deemed_iblc = _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)
"""

new_block = """    prev = _previous_run(run)
    deemed_iblc = ZERO
    if prev:
        # DEEMED = previous run ACTUAL (do not recompute / do not depend on route shares)
        prev_fwr = FuelWeightedResult.objects.filter(run=prev, fuel=fuel).first()
        if prev_fwr and prev_fwr.wiblc_tpl is not None:
            deemed_iblc = prev_fwr.wiblc_tpl
        else:
            deemed_iblc = _weighted_sum(prev, fuel, lambda r: r.iblc_llw_tpl)
"""

if old_block not in s:
    raise SystemExit("Pattern not found. engine_buildup.py block differs — aborting safely.")

s = s.replace(old_block, new_block, 1)
TARGET.write_text(s)

print("PATCH DONE: deemed_iblc now pulls from prev FuelWeightedResult.wiblc_tpl (fallback to _weighted_sum if missing).")
