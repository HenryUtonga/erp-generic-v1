#!/usr/bin/env python3
from pathlib import Path

VIEWS = Path("/opt/workflow/django/er_pricing/views.py")
txt = VIEWS.read_text(encoding="utf-8").splitlines(True)

def find_line(startswith: str) -> int:
    for i, line in enumerate(txt):
        if line.startswith(startswith):
            return i
    return -1

start = find_line("def inputs_edit(request, run_id: int, fuel_code: str):")
if start < 0:
    raise SystemExit("[ERROR] inputs_edit() not found")

# find end = next top-level def after inputs_edit
end = -1
for i in range(start + 1, len(txt)):
    if txt[i].startswith("def ") and not txt[i].startswith("def inputs_edit"):
        end = i
        break
    if txt[i].startswith("@login_required") and i > start + 5:
        # decorators of next view
        end = i
        break
if end < 0:
    raise SystemExit("[ERROR] Could not locate end of inputs_edit()")

block = "".join(txt[start:end])

# Ensure we are patching the expected version (guardrails)
must_contain = [
    "routes = (",
    "RoutePricingInput.objects.filter(",
    "editable_fields = [",
    'action = (request.POST.get("action") or "save")',
    'return render(',
    '"er_pricing/inputs_edit.html"',
]
for needle in must_contain:
    if needle not in block:
        raise SystemExit(f"[ERROR] Guardrail failed: missing `{needle}` inside inputs_edit block")

# Build the new inputs_edit block (drop Route.active misuse; add show_all; add toggle)
new_block = """def inputs_edit(request, run_id: int, fuel_code: str):
    run = get_object_or_404(PricingRun, id=run_id)
    fuel = get_object_or_404(FuelProduct, code=fuel_code.upper())

    # Filter: default shows only routes active in THIS run.
    # Add ?show=all to include run-inactive routes for toggling/inspection.
    show_all = (request.GET.get("show") == "all")

    base_inp_qs = RoutePricingInput.objects.filter(run=run, fuel=fuel).select_related("route")
    if not show_all:
        base_inp_qs = base_inp_qs.filter(is_active=True)

    # Only globally-active routes are eligible to appear (global master switch)
    base_inp_qs = base_inp_qs.filter(route__active=True)

    # Deterministic ordering
    base_inp_qs = base_inp_qs.order_by("route__excel_column")

    editable_fields = [
        "ex_tank_margin_usd_mt",
        "storage_loss_mbeya_pct",
        "handling_usd_m3",
        "rail_usd_tonne",
        "railage_chil_chpk_tpl",
        "railage_bt_ll_mk_tonne",
        "rail_loss_pct",
        "storage_loss_pct",
        "road_forex_usd_m3",
        "road_tpl",
        "clearing_handling_tpl",
        "road_loss_pct",
        "duty_tpl",
        "excise_duty_tpl",
        "route_share_pct",
        "deemed_iblc_tpl",
    ]

    if request.method == "POST":
        action = (request.POST.get("action") or "save").strip().lower()

        # Toggle a single RoutePricingInput active/inactive for THIS run+fuel
        if action == "toggle":
            inp_id = (request.POST.get("inp_id") or "").strip()
            if not inp_id.isdigit():
                messages.error(request, "Toggle failed: invalid row id.")
                qs = "?show=all" if show_all else ""
                return redirect(f"/er-pricing/runs/{run.id}/inputs/{fuel.code}/{qs}")

            inp = get_object_or_404(RoutePricingInput, id=int(inp_id), run=run, fuel=fuel)

            if not inp.route.active:
                messages.error(request, "Cannot activate this route because it is globally inactive.")
            else:
                inp.is_active = not inp.is_active
                inp.save(update_fields=["is_active"])
                state = "ACTIVE" if inp.is_active else "INACTIVE"
                messages.success(
                    request,
                    f"Route {inp.route.excel_column} ({inp.route.route_name}) set to {state} for this run."
                )

            qs = "?show=all" if show_all else ""
            return redirect(f"/er-pricing/runs/{run.id}/inputs/{fuel.code}/{qs}")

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

                # 2) Core defaults snapshot into RoutePricingInput (run+fuel) -- ACTIVE ONLY (safe)
                qs = RoutePricingInput.objects.filter(run=run, fuel=fx, is_active=True)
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
                f"Reloaded defaults: globals snapshot updated {fuels_updated} fuels / {route_rows_updated} active rows; negotiated defaults applied to {negotiated_total} routes."
            )
            return redirect("er_pricing:inputs_edit", run_id=run.id, fuel_code=fuel.code)

        check_mode = (action == "check")
        ok = True
        row_objs = []

        for inp in base_inp_qs:
            r = inp.route
            touched = False
            prefix = f"r_{inp.id}_"

            for f in editable_fields:
                key = prefix + f
                if key not in request.POST:
                    continue

                raw = (request.POST.get(key) or "").strip()
                if raw == "":
                    continue

                try:
                    setattr(inp, f, Decimal(raw))
                    touched = True
                except (InvalidOperation, ValueError):
                    ok = False
                    messages.error(
                        request,
                        f"Invalid number for {r.excel_column} ({r.route_name}) field: {f}",
                    )
                    break

            if not ok:
                break

            if not check_mode:
                if touched:
                    inp.user_modified = True
                fields_to_update = (editable_fields + ["user_modified"]) if touched else editable_fields
                inp.save(update_fields=fields_to_update)

            row_objs.append({"route": r, "inp": inp})

        if ok:
            if check_mode:
                preview_fields = _preview_attach_inputs(row_objs, fuel)
                messages.success(request, f"Preview calculated for {fuel.name}.")
                return render(request, "er_pricing/inputs_edit.html", {
                    "run": run,
                    "reviews": run.reviews.all(),
                    "fuel": fuel,
                    "rows": row_objs,
                    "editable_fields": editable_fields,
                    "preview_fields": preview_fields,
                    "field_labels": FIELD_LABELS,
                    "show_all": show_all,
                })
            else:
                messages.success(request, f"Saved inputs for {fuel.name}.")
                return redirect("er_pricing:run_detail", run_id=run.id)

    rows = [{"route": inp.route, "inp": inp} for inp in base_inp_qs]

    return render(
        request,
        "er_pricing/inputs_edit.html",
        {
            "run": run,
            "reviews": run.reviews.all(),
            "fuel": fuel,
            "rows": rows,
            "editable_fields": editable_fields,
            "field_labels": FIELD_LABELS,
            "show_all": show_all,
        },
    )
"""

# Replace the old block with the new block
txt[start:end] = [new_block + "\n"]

VIEWS.write_text("".join(txt), encoding="utf-8")
print("[OK] Rewrote inputs_edit with run-scoped activation + ?show=all + action=toggle")
print(f"[OK] Updated: {VIEWS}")
