#!/usr/bin/env python3
from pathlib import Path

V = Path("/opt/workflow/django/er_pricing/views.py")
txt = V.read_text(encoding="utf-8").splitlines(True)

def find_line(startswith: str) -> int:
    for i, line in enumerate(txt):
        if line.startswith(startswith):
            return i
    return -1

start = find_line("def run_create(request):")
if start < 0:
    raise SystemExit("[ERROR] run_create() not found")

# end is next @login_required after start (or next def at top level)
end = -1
for i in range(start + 1, len(txt)):
    if txt[i].startswith("@login_required") and i > start + 2:
        end = i
        break
    if txt[i].startswith("def ") and i > start + 2:
        end = i
        break
if end < 0:
    raise SystemExit("[ERROR] Could not locate end of run_create()")

old = "".join(txt[start:end])

# Guardrails: ensure we’re patching the known version
needles = [
    'def run_create(request):',
    'form = PricingRunForm(',
    'run.status = "DRAFT"',
    'RoutePricingInput.objects.get_or_create',
    'return render(request, "er_pricing/run_create.html", {"form": form})',
]
for n in needles:
    if n not in old:
        raise SystemExit(f"[ERROR] Guardrail missing `{n}` in current run_create()")

new = """def run_create(request):
    # Two-step flow:
    #  1) Create run + seed RoutePricingInput (all globally-active routes, is_active=True)
    #  2) Show selection UI to deactivate unwanted routes for this run (run-scoped)
    if request.method == "POST":
        action = (request.POST.get("action") or "create").strip().lower()

        # Step 2 submit: set active routes for this run
        if action == "set_routes":
            run_id = (request.POST.get("run_id") or "").strip()
            if not run_id.isdigit():
                messages.error(request, "Invalid run id.")
                return redirect("er_pricing:run_list")

            run = get_object_or_404(PricingRun, id=int(run_id))

            selected = request.POST.getlist("active_inp_ids")
            selected_ids = set()
            for x in selected:
                x = (x or "").strip()
                if x.isdigit():
                    selected_ids.add(int(x))

            # Only affect rows whose underlying Route is globally active
            qs_all = RoutePricingInput.objects.filter(run=run, route__active=True)

            # Default everything OFF, then ON for selected IDs
            qs_all.update(is_active=False)
            if selected_ids:
                qs_all.filter(id__in=list(selected_ids)).update(is_active=True)

            messages.success(request, f"Route selection saved for run {run.run_date}.")
            return redirect("er_pricing:run_detail", run_id=run.id)

        # Step 1 submit: create run
        form = PricingRunForm(request.POST)
        if form.is_valid():
            run = form.save(commit=False)
            run.created_by = request.user
            run.status = "DRAFT"
            run.save()

            # Seed inputs using the canonical helper (sets is_active=True)
            created_rows = seed_route_inputs_for_run(run)
            messages.info(request, f"Inputs seeded: {created_rows} new rows.")

            # Build grouped data for selection UI (Fuel -> list of {route, inp})
            grouped = {"PETROL": [], "GASOIL": [], "KEROSENE": []}
            qs = (
                RoutePricingInput.objects
                .filter(run=run, route__active=True)
                .select_related("fuel", "route", "route__supplier")
                .order_by("fuel__code", "route__excel_column")
            )
            for inp in qs:
                code = (inp.fuel.code or "").upper()
                grouped.setdefault(code, []).append({"route": inp.route, "inp": inp})

            return render(request, "er_pricing/run_route_select.html", {"run": run, "grouped": grouped})

    # GET
    form = PricingRunForm()
    return render(request, "er_pricing/run_create.html", {"form": form})
"""

txt[start:end] = [new + "\n"]

V.write_text("".join(txt), encoding="utf-8")
print("[OK] Patched run_create(): added route selection UI + removed broken negotiated block")
print(f"[OK] Updated: {V}")
