from pathlib import Path
import re

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

# 1) replace the import line inside run_build()
old_import = (
    "    from er_pricing.engine_buildup import build_weighted_iblc_only_for_run, "
    "BuildUpInputs, compute_buildup_ac_chain\n"
)
new_import = "    from er_pricing.engine_buildup import build_fuel_buildup_for_run\n"

if old_import not in text:
    raise SystemExit("Expected engine_buildup import line not found.")

text = text.replace(old_import, new_import, 1)

# 2) replace the whole per-fuel build-up persistence block
pattern = re.compile(
    r'''    for fuel in fuels:\n'''
    r'''        # 1\) Weighted IBLC \(AC14\)\n'''
    r'''        fwr = build_weighted_iblc_only_for_run\(run, fuel\)\n'''
    r'''(?:.*?\n)*?'''
    r'''        pbr\.save\(\)\n''',
    re.DOTALL
)

replacement = """    for fuel in fuels:
        # Delegate weighted IBLC + build-up persistence to the engine
        fwr, pbr = build_fuel_buildup_for_run(run, fuel, {})
        pbr.wiblc_tpl = fwr.wiblc_tpl
        pbr.diblc_tpl = fwr.diblc_tpl
        pbr.save(update_fields=["wiblc_tpl", "diblc_tpl"])
"""

new_text, count = pattern.subn(replacement, text, count=1)
if count != 1:
    raise SystemExit(f"Expected to replace exactly 1 buildup block, replaced {count}.")

path.write_text(new_text)
print(f"Patched: {path}")
