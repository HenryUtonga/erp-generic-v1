#!/usr/bin/env bash
set -euo pipefail

echo "Patching apply_negotiated_defaults() in /app/er_pricing/views.py ..."

sudo docker compose exec -T web bash -lc "python - <<'PY'
import re
from pathlib import Path

path = Path('/app/er_pricing/views.py')
text = path.read_text(encoding='utf-8')

pattern = r'(?ms)^def apply_negotiated_defaults\\(run: PricingRun, fuel: FuelProduct\\) -> int:.*?^def inputs_edit\\('
m = re.search(pattern, text)
if not m:
    raise SystemExit('ERROR: Could not find apply_negotiated_defaults() block (or def inputs_edit) to replace.')

replacement = '''def apply_negotiated_defaults(run: PricingRun, fuel: FuelProduct) -> int:
    \\"\\"
    Fill missing/zero negotiated fields in RoutePricingInput from RouteNegotiatedValue.

    Source: latest active NegotiationSet (fallback latest by valid_from).
    Target: RoutePricingInput rows for the given run+fuel where user_modified=False.
    Rule: only fill a field if current value is blank/None/zero.

    Returns count of RoutePricingInput rows updated.
    \\"\\"
    ns = NegotiationSet.objects.filter(is_active=True).order_by(\"-valid_from\", \"-created_at\").first()
    if ns is None:
        ns = NegotiationSet.objects.all().order_by(\"-valid_from\", \"-created_at\").first()
    if ns is None:
        return 0

    # Build dict: {route_id: {key: value}}
    vals: dict[int, dict[str, object]] = {}
    q = RouteNegotiatedValue.objects.filter(negotiation_set=ns, route__fuel=fuel).values(\"route_id\", \"key\", \"value\")
    for v in q:
        rid = int(v[\"route_id\"])
        vals.setdefault(rid, {})[v[\"key\"]] = v[\"value\"]

    # Map negotiated keys (stored in RouteNegotiatedValue.key) -> RoutePricingInput field names
    KEYMAP = {
        \"Ex-Tank Margin\": \"ex_tank_margin_usd_mt\",
        \"Storage loss (%)\": \"storage_loss_pct\",
        \"Handling (US$/M3)\": \"handling_usd_m3\",
        \"RAIL US$ Tonne\": \"rail_usd_tonne\",
        \"Railage (Chil-Chpk) (tpl)\": \"railage_chil_chpk_tpl\",
        \"Railage (BT-LL) (MK/tonne)\": \"railage_bt_ll_mk_tonne\",
        \"Road (forex)\": \"road_forex_usd_m3\",
        \"Road (tpl)\": \"road_tpl\",
        \"Clearing Charge(tpl)\": \"clearing_handling_tpl\",
        \"Rail loss (%)\": \"rail_loss_pct\",
        \"ROAD loss (%) *\": \"road_loss_pct\",
        \"DUTY } ( to calc\": \"duty_tpl\",
        \"EXCISE DUTY } ( rd loss\": \"excise_duty_tpl\",
    }

    negotiated_fields = list(dict.fromkeys(KEYMAP.values()))  # unique, keep order
    qs = RoutePricingInput.objects.select_related(\"route\").filter(run=run, fuel=fuel, user_modified=False)

    updated = 0

    for row in qs:
        route_map = vals.get(row.route_id) or {}
        dirty = []

        for key, field in KEYMAP.items():
            if not hasattr(row, field):
                continue

            cur = getattr(row, field, None)
            try:
                cur_val = Decimal(str(cur)) if cur not in (None, \"\") else Decimal(\"0\")
            except Exception:
                cur_val = Decimal(\"0\")

            # Fill only if blank/None/zero
            if cur in (None, \"\") or cur_val == Decimal(\"0\"):
                if key in route_map and route_map[key] not in (None, \"\"):
                    setattr(row, field, route_map[key])
                    dirty.append(field)

        if dirty:
            row.save(update_fields=dirty)
            updated += 1

    return updated


def inputs_edit('''

new_text = text[:m.start()] + replacement + text[m.end()-len('def inputs_edit('):]
path.write_text(new_text, encoding='utf-8')
print('OK: apply_negotiated_defaults() replaced successfully.')
PY"

echo "Running python compile check..."
sudo docker compose exec -T web bash -lc "python -m py_compile /app/er_pricing/views.py && echo PY_COMPILE_OK"

echo "Done."
