#!/usr/bin/env bash
set -euo pipefail
cd /opt/workflow

echo "[1/3] Patch run_detail button label + method..."
sudo docker compose exec -T web sh -lc '
cd /app
python3 - <<PY
from pathlib import Path

p = Path("er_pricing/templates/er_pricing/run_detail.html")
t = p.read_text(encoding="utf-8")

old = """        <form method="get"
              action="{% url 'er_pricing:buildup_inputs_all' run_id=run.id %}"
              style="margin:0;">
          <button type="submit"
                  class="btn-action btn-action-blue">
            BuildUp Inputs
          </button>
        </form>"""

new = """        <form method="post"
              action="{% url 'er_pricing:buildup_inputs_all' run_id=run.id %}"
              style="margin:0;">
          {% csrf_token %}
          <button type="submit"
                  class="btn-action btn-action-blue">
            Reload Defaults
          </button>
        </form>"""

if old not in t:
    raise SystemExit("ERROR: expected button block not found in run_detail.html")

p.write_text(t.replace(old, new), encoding="utf-8")
print("OK: run_detail.html button updated")
PY
'

echo "[2/3] Replace buildup_inputs_all view to reload levies + recompute build-up (no route recalcs)..."
sudo docker compose exec -T web sh -lc '
cd /app
python3 - <<PY
from pathlib import Path
import re

views = Path("er_pricing/views.py")
t = views.read_text(encoding="utf-8")

# Ensure imports exist
if "from django.contrib import messages" not in t:
    t = t.replace("from django.shortcuts import", "from django.contrib import messages\nfrom django.shortcuts import", 1)
if "get_object_or_404" not in t and "from django.shortcuts import redirect, render" in t:
    t = t.replace("from django.shortcuts import redirect, render", "from django.shortcuts import get_object_or_404, redirect, render")

# Make sure FuelGlobalSettings is imported (it should be, but enforce)
if "FuelGlobalSettings" not in t:
    # try extend existing .models import line
    m = re.search(r"^from \\.models import (.+)$", t, flags=re.M)
    if m:
        names = [x.strip() for x in m.group(1).split(",")]
        if "FuelGlobalSettings" not in names:
            names.append("FuelGlobalSettings")
            t = t[:m.start(1)] + ", ".join(names) + t[m.end(1):]
    else:
        t = "from .models import FuelGlobalSettings\n" + t

# Find the buildup_inputs_all function block and replace it completely
m = re.search(r"@login_required\s*def buildup_inputs_all\(request, run_id: int\):.*?(?=^@login_required|^def \w+\(|\Z)", t, flags=re.S|re.M)
if not m:
    raise SystemExit("ERROR: Could not locate buildup_inputs_all function in views.py")

new_func = """
@login_required
def buildup_inputs_all(request, run_id: int):
    \"""
    ACTION ENDPOINT (no UI page):
    - POST: Reload levies (AC19–AC27) from FuelGlobalSettings into BuildUpUserInput for this run,
            then recompute PriceBuildUpResult using existing weighted results (no route recalcs).
    - GET: Redirect back to run_detail (old manual editor page is deprecated).
    \"""
    run = get_object_or_404(PricingRun, id=run_id)

    if request.method != "POST":
        messages.info(request, "BuildUp Inputs page deprecated. Use Globals then click Reload Defaults.")
        return redirect("er_pricing:run_detail", run_id=run.id)

    fuels = FuelProduct.objects.all().order_by("name")

    # 1) Sync levies into run snapshot
    updated = 0
    for fuel in fuels:
        ui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)
        fg = FuelGlobalSettings.objects.filter(fuel=fuel).first()
        if not fg:
            continue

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
        updated += 1

    # 2) Recompute build-up results using existing weighted IBLC (no route recalcs)
    from er_pricing.models import FuelWeightedResult, PriceBuildUpResult

    recomputed = 0
    for fuel in fuels:
        fwr = FuelWeightedResult.objects.filter(run=run, fuel=fuel).first()
        if not fwr:
            continue

        ui = BuildUpUserInput.objects.get(run=run, fuel=fuel)

        bi = BuildUpInputs(
            actual_iblc=fwr.wiblc_tpl,
            deemed_iblc=fwr.diblc_tpl,
            ac19=ui.ac19, ac20=ui.ac20, ac21=ui.ac21, ac22=ui.ac22, ac23=ui.ac23,
            ac24=ui.ac24, ac25=ui.ac25, ac26=ui.ac26, ac27=ui.ac27,
            ac36=getattr(ui, "ac36", 0),
            ac38=getattr(ui, "ac38", 0), ac39=getattr(ui, "ac39", 0), ac40=getattr(ui, "ac40", 0),
            ac42=getattr(ui, "ac42", 0),
        )

        out = compute_buildup_ac_chain(bi)

        PriceBuildUpResult.objects.update_or_create(
            run=run, fuel=fuel,
            defaults=out,
        )
        recomputed += 1

    messages.success(request, f"Reload Defaults: levies synced for {updated} fuels; build-up recomputed for {recomputed} fuels.")
    return redirect("er_pricing:run_detail", run_id=run.id)
"""

t2 = t[:m.start()] + new_func + "\n" + t[m.end():]
views.write_text(t2, encoding="utf-8")
print("OK: buildup_inputs_all repurposed as Reload Defaults (levies only)")
PY
'

echo "[3/3] Restart web..."
sudo docker compose restart web >/dev/null
echo "DONE."
