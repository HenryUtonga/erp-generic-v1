from pathlib import Path

p = Path("/opt/workflow/django/er_pricing/engine_buildup.py")
src = p.read_text()

old1 = '''    for _ in range(AUTO_LEVY_MAX_ITERS):

        # Kerosene does NOT apply road levy
        is_kerosene = getattr(inp, "fuel_code", "") == "KEROSENE"
'''
new1 = '''    for _ in range(AUTO_LEVY_MAX_ITERS):
'''
src = src.replace(old1, new1)

old2 = '''        new_rural_levy = pump_price * AUTO_RURAL_PCT

        if is_kerosene:
            new_road_levy = ZERO
        else:
            new_road_levy = (pump_price * AUTO_ROAD_PCT) + AUTO_ROAD_FIXED_TAMBALA
'''
new2 = '''        new_rural_levy = pump_price * AUTO_RURAL_PCT
        new_road_levy = (pump_price * AUTO_ROAD_PCT) + AUTO_ROAD_FIXED_TAMBALA
'''
src = src.replace(old2, new2)

old3 = '''    # Build inputs from DB (standardized chain for all fuels)

    ui = { (k or "").strip().upper(): v for k, v in (user_inputs or {}).items() }
'''
new3 = '''    # Build inputs from DB (standardized chain for all fuels)

    if (fuel.code or "").strip().upper() == "KEROSENE":
        ui_row.ac20 = ZERO
        ui_row.save(update_fields=["ac20"])

    ui = { (k or "").strip().upper(): v for k, v in (user_inputs or {}).items() }
'''
src = src.replace(old3, new3)

p.write_text(src)
print("Patched kerosene road levy fix in build_fuel_buildup_for_run().")
