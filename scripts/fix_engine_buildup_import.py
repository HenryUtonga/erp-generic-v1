from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/engine_buildup.py")
text = path.read_text()

old = """from .models import (
    PricingRun,
    FuelProduct,
    RoutePricingInput,
    RoutePricingResult,
    FuelWeightedResult,
    PriceBuildUpResult,
    BuildUpUserInput,
)
"""

new = """from .models import (
    PricingRun,
    FuelProduct,
    RoutePricingInput,
    RoutePricingResult,
    FuelWeightedResult,
    PriceBuildUpResult,
    BuildUpUserInput,
    FuelGlobalSettings,
)
"""

if old not in text:
    raise SystemExit("Expected import block not found exactly. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)

print("Patched:", path)
