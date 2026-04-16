#!/usr/bin/env bash
set -euo pipefail
cd /opt/workflow

CSV="/opt/workflow/data/er_pricing/run2_negotiated_routes_extracted.csv"

sudo docker compose exec -T web sh -lc "python manage.py shell -c '
from decimal import Decimal
import csv, re
from collections import defaultdict

from er_pricing.models import FuelProduct, Route, NegotiationSet, RouteNegotiatedValue

def norm(s):
    s = \"\" if s is None else str(s)
    s = s.strip().lower()
    s = s.replace(\"–\",\"-\").replace(\"—\",\"-\")
    s = re.sub(r\"\\s+\", \" \", s)
    s = re.sub(r\"[^a-z0-9\\- /]\", \"\", s)
    return s

def to_decimal(x):
    try:
        return Decimal(str(x).replace(\",\",\" \").strip().replace(\" \",\"\"))
    except Exception:
        return Decimal(\"0\")

# active negotiation set
ns = (NegotiationSet.objects.filter(is_active=True).order_by(\"-valid_from\").first()
      or NegotiationSet.objects.order_by(\"-valid_from\").first())
if not ns:
    raise SystemExit(\"ERROR: No NegotiationSet exists.\")

print(\"Using NegotiationSet:\", ns.id, ns.valid_from, \"active=\", ns.is_active)

# cache routes by normalized keys
routes = list(Route.objects.select_related(\"fuel\",\"supplier\").all())
route_index = defaultdict(list)
for r in routes:
    route_index[(norm(r.fuel.code), norm(r.supplier.name))].append(r)

def find_route(fuel_code, supplier_name, route_main):
    key = (norm(fuel_code), norm(supplier_name))
    candidates = route_index.get(key) or []
    nr = norm(route_main)

    # exact match
    for r in candidates:
        if norm(r.route_name) == nr:
            return r
    # relaxed: ignore spaces
    for r in candidates:
        if norm(r.route_name).replace(\" \",\"\") == nr.replace(\" \",\"\"):
            return r
    # contains fallback
    for r in candidates:
        a = norm(r.route_name)
        if nr in a or a in nr:
            return r
    return None

processed = 0
inserted = 0
updated = 0

unmatched = defaultdict(int)

# read CSV from host path (mounted on host); we must read it OUTSIDE container?
# We will instead load CSV content via python by reading from /tmp using heredoc input.
' 1>&2"
echo "NOTE: This script is a template; next step I will give you the guaranteed no-cut version that streams the CSV into the container safely."
