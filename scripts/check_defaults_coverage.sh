#!/usr/bin/env bash
set -euo pipefail
cd /opt/workflow

sudo docker compose exec -T web sh -lc 'python manage.py shell -c "
from er_pricing.models import FuelProduct, FuelGlobalSettings, ERGlobalSettings, NegotiationSet, RouteNegotiatedValue
from er_pricing.views import TERM_KEYS

print(\"=== GLOBAL DEFAULTS COVERAGE ===\")
eg = ERGlobalSettings.objects.first()
print(\"ERGlobalSettings.exchange_rate_usd_mwk:\", getattr(eg, \"exchange_rate_usd_mwk\", None))

for f in FuelProduct.objects.all().order_by(\"code\"):
    fg = FuelGlobalSettings.objects.filter(fuel=f).first()
    print(\"Fuel\", f.code, \"FuelGlobalSettings exists:\", bool(fg))
    if fg:
        print(\"  density=\", fg.density, \" platts_fob_usd_mt=\", fg.platts_fob_usd_mt)

print(\"\\n=== NEGOTIATED DEFAULTS COVERAGE ===\")
ns = (NegotiationSet.objects.filter(is_active=True).order_by(\"-valid_from\").first()
      or NegotiationSet.objects.order_by(\"-valid_from\").first())
print(\"NegotiationSet:\", (ns.id if ns else None), (ns.valid_from if ns else None), \"active=\", (ns.is_active if ns else None))

if not ns:
    raise SystemExit(\"ERROR: No NegotiationSet found\")

keys = [k for k,_ in TERM_KEYS]
missing_by_fuel = {}

for f in FuelProduct.objects.all().order_by(\"code\"):
    q = RouteNegotiatedValue.objects.filter(negotiation_set=ns, route__fuel=f)
    present = set(q.values_list(\"key\", flat=True))
    missing = [k for k in keys if k not in present]
    missing_by_fuel[f.code] = missing
    print(\"Fuel\", f.code, \"negotiated keys present:\", len(present), \"missing:\", len(missing))
    if missing:
        print(\"  missing keys:\", missing)

print(\"\\nDONE\")
" 1>&2'
