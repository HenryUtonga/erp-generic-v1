#!/usr/bin/env python3
from pathlib import Path

VIEWS = Path("/opt/workflow/django/er_pricing/views.py")

def die(msg: str):
    raise SystemExit(f"[ERROR] {msg}")

txt = VIEWS.read_text(encoding="utf-8")

# 1) Inject show/show_all right after run+fuel are loaded
needle_header = (
    "def inputs_edit(request, run_id: int, fuel_code: str):\n"
    "    run = get_object_or_404(PricingRun, id=run_id)\n"
    "    fuel = get_object_or_404(FuelProduct, code=fuel_code.upper())\n"
)
if needle_header not in txt:
    die("Could not find inputs_edit header block (run/fuel).")

inject_show = (
    needle_header +
    "\n"
    "    # UI filter: show only active-in-run by default; allow viewing all (active+inactive-in-run)\n"
    "    show = (request.GET.get(\"show\") or \"active\").strip().lower()\n"
    "    show_all = (show == \"all\")\n"
)
txt = txt.replace(needle_header, inject_show, 1)

# 2) Replace the routes queryset block to:
#    - ALWAYS exclude globally inactive routes (Route.active=False)
#    - default view: only run-scoped active inputs (RoutePricingInput.is_active=True)
#    - show=all: include both active+inactive inputs (still only for globally active routes)
old_routes_block = (
    "    # Show only run-scoped active routes (do NOT use Route.active here)\n"
    "    routes = (\n"
    "        Route.objects\n"
    "        .filter(\n"
    "            id__in=RoutePricingInput.objects.filter(run=run, fuel=fuel, is_active=True).values(\"route_id\")\n"
    "        )\n"
    "        .order_by(\"excel_column\")\n"
    "    )\n"
)

if old_routes_block not in txt:
    die("Could not find the existing routes queryset block to replace. It may have been edited already.")

new_routes_block = (
    "    # Routes shown on Inputs page:\n"
    "    # - Always exclude globally inactive routes (Route.active=False)\n"
    "    # - Default: show only run-scoped active inputs\n"
    "    # - show=all: show both active + inactive inputs for this run\n"
    "    inp_qs = RoutePricingInput.objects.filter(run=run, fuel=fuel)\n"
    "    if not show_all:\n"
    "        inp_qs = inp_qs.filter(is_active=True)\n"
    "\n"
    "    routes = (\n"
    "        Route.objects\n"
    "        .filter(active=True, id__in=inp_qs.values(\"route_id\"))\n"
    "        .order_by(\"excel_column\")\n"
    "    )\n"
)
txt = txt.replace(old_routes_block, new_routes_block, 1)

# 3) Add POST action handler for toggle (per-run activation)
#    Insert just after: action = (...) line.
toggle_insertion_point = '        action = (request.POST.get("action") or "save").strip().lower()\n'
if toggle_insertion_point not in txt:
    die("Could not find action=... line inside POST handler.")

toggle_block = (
    toggle_insertion_point +
    "\n"
    "        if action == \"toggle\":\n"
    "            try:\n"
    "                inp_id = int((request.POST.get(\"inp_id\") or \"0\").strip())\n"
    "            except Exception:\n"
    "                inp_id = 0\n"
    "\n"
    "            target = RoutePricingInput.objects.select_related(\"route\").filter(\n"
    "                id=inp_id, run=run, fuel=fuel\n"
    "            ).first()\n"
    "\n"
    "            if not target:\n"
    "                messages.error(request, \"Toggle failed: input row not found.\")\n"
    "            elif not getattr(target.route, \"active\", True):\n"
    "                messages.warning(request, \"This route is globally inactive and cannot be enabled in a run.\")\n"
    "            else:\n"
    "                target.is_active = not bool(target.is_active)\n"
    "                target.save(update_fields=[\"is_active\"])\n"
    "                messages.success(\n"
    "                    request,\n"
    "                    f\"Route {target.route.excel_column} ({target.route.route_name}) is now \"\n"
    "                    f\"{'ACTIVE' if target.is_active else 'INACTIVE'} for this run.\"\n"
    "                )\n"
    "\n"
    "            url = reverse(\"er_pricing:inputs_edit\", kwargs={\"run_id\": run.id, \"fuel_code\": fuel.code})\n"
    "            if show_all:\n"
    "                url += \"?show=all\"\n"
    "            return redirect(url)\n"
    "\n"
)
txt = txt.replace(toggle_insertion_point, toggle_block, 1)

VIEWS.write_text(txt, encoding="utf-8")
print("[OK] Patched views.py: added show filter + per-run toggle action + excluded globally inactive routes.")
print(f"[OK] File updated: {VIEWS}")
