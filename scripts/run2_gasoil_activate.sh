#!/usr/bin/env bash
set -e

RUN_ID=2
FUEL_CODE="GASOIL"

sudo docker compose exec -T web sh -lc "python manage.py shell -c '
from er_pricing.models import RoutePricingInput, FuelProduct

RUN_ID = 2
fuel = FuelProduct.objects.get(code=\"GASOIL\")

qs = RoutePricingInput.objects.filter(run_id=RUN_ID, fuel=fuel)

print(\"RUN\", RUN_ID, \"FUEL GASOIL\")
print(\"Total rows:\", qs.count())
print(\"Currently active:\", qs.filter(is_active=True).count())
'"
