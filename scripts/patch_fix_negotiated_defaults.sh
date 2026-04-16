#!/bin/bash
set -e

echo "🔧 Patching apply_negotiated_defaults()..."

sudo docker compose exec -T web python - <<'PY'
import re
from pathlib import Path

path = Path("/app/er_pricing/views.py")
text = path.read_text(encoding="utf-8")

pattern = r'(?ms)^def apply_negotiated_defaults\(run: PricingRun, fuel: FuelProduct\) -> int:.*?^def inputs_edit\('
match = re.search(pattern, text)

if not match:
    raise SystemExit("❌ Could not locate apply_negotiated_defaults block")

replacement = '''def apply_negotiated_defaults(run: PricingRun, fuel: FuelProduct) -> int:
    """
    Restore negotiated defaults into RoutePricingInput.

    Sources:
      - NegotiationSet (latest active or latest by valid_from)
      - RouteNegotiatedValue
    Only fills blank/zero fields where user_modified=False.
    """
    ns = NegotiationSet.objects.filter(is_active=True).order_by("-valid_from", "-created_at").first()
    if ns is None:
        ns = NegotiationSet.objects.all().order_by("-valid_from", "-created_at").first()
    if ns is None:
        return 0

    # Build map: {route_id: {key: value}}
    vals = {}
    q = RouteNegotiatedValue.objects.filter(
        negotiation_set=ns,
        route__fuel=fuel
    ).values("route_id", "key", "value")

    for v in q:
        rid = int(v["route_id"])
        vals.setdefault(rid, {})[v["key"]] = v["value"]

    KEYMAP = {
        "Ex-Tank Margin": "ex_tank_margin_usd_mt",
        "Storage loss (%)": "storage_loss_pct",
        "Handling (US$/M3)": "handling_usd_m3",
        "RAIL US$ Tonne": "rail_usd_tonne",
        "Railage (Chil-Chpk) (tpl)": "railage_chil_chpk_tpl",
        "Railage (BT-LL) (MK/tonne)": "railage_bt_ll_mk_tonne",
        "Road (forex)": "road_forex_usd_m3",
        "Road (tpl)": "road_tpl",
        "Clearing Charge(tpl)": "clearing_handling_tpl",
        "Rail loss (%)": "rail_loss_pct",
        "ROAD loss (%) *": "road_loss_pct",
        "DUTY } ( to calc": "duty_tpl",
        "EXCISE DUTY } ( rd loss": "excise_duty_tpl",
    }

    qs = RoutePricingInput.objects.filter(
        run=run,
        fuel=fuel,
        user_modified=False
    )

    updated = 0

    for row in qs:
        route_map = vals.get(row.route_id, {})
        dirty = []

        for key, field in KEYMAP.items():
            if not hasattr(row, field):
                continue

            cur = getattr(row, field, None)

            try:
                from decimal import Decimal
                cur_val = Decimal(str(cur)) if cur not in (None, "") else Decimal("0")
            except Exception:
                cur_val = Decimal("0")

            if (cur in (None, "") or cur_val == Decimal("0")) and key in route_map:
                setattr(row, field, route_map[key])
                dirty.append(field)

        if dirty:
            row.save(update_fields=dirty)
            updated += 1

    return updated


def inputs_edit('''

new_text = text[:match.start()] + replacement + text[match.end()-len("def inputs_edit("):]
path.write_text(new_text, encoding="utf-8")

print("✅ apply_negotiated_defaults successfully replaced")
PY

echo "🔎 Checking syntax..."
sudo docker compose exec web python -m py_compile /app/er_pricing/views.py

echo "✅ Patch complete."
