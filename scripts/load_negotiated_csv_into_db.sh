#!/usr/bin/env bash
set -euo pipefail
cd /opt/workflow

sudo docker compose exec -T web sh -lc 'python manage.py shell -c "
from decimal import Decimal
import csv, re
from collections import defaultdict

from er_pricing.models import FuelProduct, Route, NegotiationSet, RouteNegotiatedValue

CSV_PATH = \"/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv\"

def norm(s):
    s = \"\" if s is None else str(s)
    s = s.strip().lower()
    s = s.replace(\"–\",\"-\").replace(\"—\",\"-\")
    s = re.sub(r\"\\s+\", \" \", s)
    s = re.sub(r\"[^a-z0-9\\- /]\", \"\", s)
    return s

def to_dec(x):
    if x is None:
        return Decimal(\"0\")
    s = str(x).strip().replace(\",\", \"\")
    if s == \"\":
        return Decimal(\"0\")
    return Decimal(s)

# active negotiation set
ns = (NegotiationSet.objects.filter(is_active=True).order_by(\"-valid_from\").first()
      or NegotiationSet.objects.order_by(\"-valid_from\").first())
if not ns:
    raise SystemExit(\"ERROR: No NegotiationSet exists.\")

print(\"Using NegotiationSet:\", ns.id, ns.valid_from, \"active=\", ns.is_active)

# Build route cache: (fuel_code, supplier_norm) -> list[Route]
routes = list(Route.objects.select_related(\"fuel\",\"supplier\").all())
route_bucket = defaultdict(list)
for r in routes:
    route_bucket[(norm(r.fuel.code), norm(r.supplier.name))].append(r)

def find_route(fuel_code, supplier, route_main):
    key = (norm(fuel_code), norm(supplier))
    candidates = route_bucket.get(key) or []
    nr = norm(route_main)

    # exact
    for r in candidates:
        if norm(r.route_name) == nr:
            return r
    # ignore spaces
    for r in candidates:
        if norm(r.route_name).replace(\" \", \"\") == nr.replace(\" \", \"\"):
            return r
    # contains
    for r in candidates:
        a = norm(r.route_name)
        if nr in a or a in nr:
            return r
    return None

processed = 0
ins = 0
upd = 0
unmatched = defaultdict(int)
bad_rows = 0

with open(CSV_PATH, newline=\"\") as f:
    rd = csv.DictReader(f)
    for row in rd:
        processed += 1
        fuel_code = (row.get(\"fuel_code\") or \"\").strip().upper()
        supplier  = (row.get(\"supplier\") or \"\").strip()
        route_main= (row.get(\"route_main\") or \"\").strip()
        key       = (row.get(\"key\") or \"\").strip()
        value_raw = row.get(\"value\")

        if not (fuel_code and supplier and route_main and key):
            bad_rows += 1
            continue

        route = find_route(fuel_code, supplier, route_main)
        if not route:
            unmatched[(fuel_code, supplier, route_main)] += 1
            continue

        val = to_dec(value_raw)

        obj, created = RouteNegotiatedValue.objects.get_or_create(
            negotiation_set=ns,
            route=route,
            key=key,
            defaults={\"value\": val},
        )
        if created:
            ins += 1
        else:
            if obj.value != val:
                obj.value = val
                obj.save(update_fields=[\"value\"])
                upd += 1

print(\"DONE\")
print(\"processed_rows=\", processed)
print(\"inserted=\", ins)
print(\"updated=\", upd)
print(\"bad_rows_skipped=\", bad_rows)
print(\"unmatched_route_rows=\", sum(unmatched.values()))

if unmatched:
    print(\"\\n=== UNMATCHED (fuel,supplier,route_main) SAMPLE ===\")
    i = 0
    for (fc, sup, rt), cnt in sorted(unmatched.items(), key=lambda x: -x[1]):
        print(f\"{cnt:>3}  | {fc} | {sup} | {rt}\")
        i += 1
        if i >= 40:
            break
" 1>&2'
