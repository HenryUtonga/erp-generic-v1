#!/usr/bin/env bash
set -euo pipefail

FILE="/opt/workflow/django/er_pricing/views.py"

# In-container path is /app/er_pricing/views.py, but we patch via container for consistency.
# We'll use python to do a deterministic text replace.

sudo docker compose exec -T web python - <<'PY'
from pathlib import Path

path = Path("/app/er_pricing/views.py")
txt = path.read_text()

needle = 'action = (request.POST.get("action") or "save").strip().lower()\n        check_mode = (action == "check")\n'
if needle not in txt:
    raise SystemExit("PATCH FAILED: could not find the exact action/check_mode block to replace.")

insert = '''action = (request.POST.get("action") or "save").strip().lower()
        if action == "defaults":
            # Reload Defaults: globals snapshot then negotiated defaults
            fuels = FuelProduct.objects.all().order_by("name")
            g = ERGlobalSettings.objects.first()
            rate = g.exchange_rate_usd_mwk if g else None

            fuels_updated = 0
            route_rows_updated = 0

            for fx in fuels:
                fg = FuelGlobalSettings.objects.filter(fuel=fx).first()
                if not fg:
                    continue

                # 1) Levies snapshot into BuildUpUserInput
                ui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fx)
                ui.ac19 = fg.ac19
                ui.ac20 = fg.ac20
                ui.ac21 = fg.ac21
                ui.ac22 = fg.ac22
                ui.ac23 = fg.ac23
                ui.ac24 = fg.ac24
                ui.ac25 = fg.ac25
                ui.ac26 = fg.ac26
                ui.ac27 = fg.ac27
                ui.save(update_fields=["ac19","ac20","ac21","ac22","ac23","ac24","ac25","ac26","ac27"])

                # 2) Core defaults snapshot into RoutePricingInput (run+fuel)
                qs = RoutePricingInput.objects.filter(run=run, fuel=fx)
                update_kwargs = {
                    "density": fg.density,
                    "platts_fob_usd_mt": fg.platts_fob_usd_mt,
                }
                if rate is not None:
                    update_kwargs["usd_mwk_rate"] = rate

                route_rows_updated += qs.update(**update_kwargs)
                fuels_updated += 1

            # 3) Negotiated defaults (fills blanks/zeros only; skips user_modified=True)
            negotiated_total = 0
            for fx in fuels:
                negotiated_total += apply_negotiated_defaults(run, fx)

            if rate is None:
                messages.warning(
                    request,
                    "Reloaded fuel defaults + levies, but ERGlobalSettings exchange rate is missing (usd_mwk_rate not updated)."
                )
            messages.success(
                request,
                f"Reloaded defaults: globals snapshot updated {fuels_updated} fuels / {route_rows_updated} rows; negotiated defaults applied to {negotiated_total} routes."
            )
            return redirect("er_pricing:inputs_edit", run_id=run.id, fuel_code=fuel.code)

        check_mode = (action == "check")
'''

txt2 = txt.replace(needle, insert)
path.write_text(txt2)
print("PATCH OK: inserted action==defaults handler")
PY
