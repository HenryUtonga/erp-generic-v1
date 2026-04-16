#!/usr/bin/env bash
set -euo pipefail
cd /opt/workflow

sudo docker compose exec -T web sh -lc 'python manage.py shell -c "
from collections import defaultdict
from er_pricing.models import FuelProduct, Route, NegotiationSet, RouteNegotiatedValue
from er_pricing.views import TERM_KEYS

keys = [k for k,_ in TERM_KEYS]

ns = (NegotiationSet.objects.filter(is_active=True).order_by(\"-valid_from\").first()
      or NegotiationSet.objects.order_by(\"-valid_from\").first())
if not ns:
    raise SystemExit(\"ERROR: No NegotiationSet found\")

print(\"NegotiationSet:\", ns.id, ns.valid_from, \"active=\", ns.is_active)
print()

for fuel in FuelProduct.objects.all().order_by(\"code\"):
    routes = list(Route.objects.filter(fuel=fuel, active=True).order_by(\"id\"))
    route_ids = [r.id for r in routes]
    present = set(RouteNegotiatedValue.objects.filter(
        negotiation_set=ns, route__fuel=fuel
    ).values_list(\"key\", flat=True))

    missing = [k for k in keys if k not in present]
    print(\"===\", fuel.code, \"=== routes:\", len(route_ids), \"present_keys:\", len(present), \"missing_keys:\", len(missing))

    # For each missing key, show how many rows would be needed if you store per route
    for k in missing:
        print(\"MISSING_KEY\", k, \"| expected_rows=\", len(route_ids))

    print()
" 1>&2'
