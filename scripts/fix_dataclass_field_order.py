from pathlib import Path

p = Path("/opt/workflow/django/er_pricing/engine_buildup.py")
src = p.read_text()

old = '''@dataclass
class BuildUpInputs:
    # Fuel context
    fuel_code: str = ""

    # IBLC inputs
    actual_iblc: Decimal = ZERO  # AC14 current run weighted
    deemed_iblc: Decimal = ZERO  # AA14 previous run weighted (for change)

    # User inputs for AC chain
    ac19: Decimal
    ac20: Decimal
    ac21: Decimal
    ac22: Decimal
    ac23: Decimal
    ac24: Decimal
    ac25: Decimal
    ac26: Decimal
    ac27: Decimal

    ac36: Decimal
    ac38: Decimal
    ac42: Decimal
'''
new = '''@dataclass
class BuildUpInputs:
    # IBLC inputs
    actual_iblc: Decimal  # AC14 current run weighted
    deemed_iblc: Decimal  # AA14 previous run weighted (for change)

    # User inputs for AC chain
    ac19: Decimal
    ac20: Decimal
    ac21: Decimal
    ac22: Decimal
    ac23: Decimal
    ac24: Decimal
    ac25: Decimal
    ac26: Decimal
    ac27: Decimal

    ac36: Decimal
    ac38: Decimal
    ac42: Decimal

    # Fuel context
    fuel_code: str = ""
'''
src = src.replace(old, new)

p.write_text(src)
print("Fixed BuildUpInputs dataclass field order.")
