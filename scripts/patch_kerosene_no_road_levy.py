from pathlib import Path

p = Path("/opt/workflow/django/er_pricing/engine_buildup.py")
src = p.read_text()

old = """    for _ in range(AUTO_LEVY_MAX_ITERS):
"""
new = """    for _ in range(AUTO_LEVY_MAX_ITERS):

        # Kerosene does NOT apply road levy
        is_kerosene = getattr(inp, "fuel_code", "") == "KEROSENE"
"""

if "is_kerosene" not in src:
    src = src.replace(old, new)

old2 = """        new_rural_levy = pump_price * AUTO_RURAL_PCT
        new_road_levy = (pump_price * AUTO_ROAD_PCT) + AUTO_ROAD_FIXED_TAMBALA
"""
new2 = """        new_rural_levy = pump_price * AUTO_RURAL_PCT

        if is_kerosene:
            new_road_levy = ZERO
        else:
            new_road_levy = (pump_price * AUTO_ROAD_PCT) + AUTO_ROAD_FIXED_TAMBALA
"""

src = src.replace(old2, new2)

p.write_text(src)

print("KEROSENE road levy rule patched.")
