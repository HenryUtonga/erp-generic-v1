from pathlib import Path

p = Path("/opt/workflow/django/er_pricing/engine_buildup.py")
src = p.read_text()

old1 = '''@dataclass
class BuildUpInputs:
    # IBLC inputs
    actual_iblc: Decimal  # AC14 current run weighted
    deemed_iblc: Decimal  # AA14 previous run weighted (for change)

    # User inputs for AC chain
'''
new1 = '''@dataclass
class BuildUpInputs:
    # Fuel context
    fuel_code: str = ""

    # IBLC inputs
    actual_iblc: Decimal = ZERO  # AC14 current run weighted
    deemed_iblc: Decimal = ZERO  # AA14 previous run weighted (for change)

    # User inputs for AC chain
'''
src = src.replace(old1, new1)

old2 = '''    road_levy = _d(inp.ac20)
    rural_levy = _d(inp.ac22)
'''
new2 = '''    is_kerosene = (getattr(inp, "fuel_code", "") or "").strip().upper() == "KEROSENE"

    road_levy = ZERO if is_kerosene else _d(inp.ac20)
    rural_levy = _d(inp.ac22)
'''
src = src.replace(old2, new2)

old3 = '''        new_rural_levy = pump_price * AUTO_RURAL_PCT
        new_road_levy = (pump_price * AUTO_ROAD_PCT) + AUTO_ROAD_FIXED_TAMBALA
'''
new3 = '''        new_rural_levy = pump_price * AUTO_RURAL_PCT
        new_road_levy = ZERO if is_kerosene else ((pump_price * AUTO_ROAD_PCT) + AUTO_ROAD_FIXED_TAMBALA)
'''
src = src.replace(old3, new3)

old4 = '''    bi = BuildUpInputs(
        actual_iblc=_d(actual_iblc),
        deemed_iblc=_d(deemed_iblc),
'''
new4 = '''    bi = BuildUpInputs(
        fuel_code=(fuel.code or "").strip().upper(),
        actual_iblc=_d(actual_iblc),
        deemed_iblc=_d(deemed_iblc),
'''
src = src.replace(old4, new4)

p.write_text(src)
print("Patched kerosene road levy inside iteration.")

