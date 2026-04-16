#!/usr/bin/env python3
from __future__ import annotations
from pathlib import Path
from datetime import datetime
import re

ROOT = Path("/opt/workflow/django")
BACKUP_DIR = Path("/opt/workflow/backups")
URLS_PY = ROOT / "er_pricing" / "urls.py"
VIEWS_PY = ROOT / "er_pricing" / "views.py"
TEMPL_DIR = ROOT / "er_pricing" / "templates" / "er_pricing"
SYSADMIN_HOME = TEMPL_DIR / "system_admin_home.html"
RUN_GLOBALS_TPL = TEMPL_DIR / "run_globals.html"

STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")

def backup(p: Path) -> None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    b = BACKUP_DIR / f"{p.name}.bak_{STAMP}"
    b.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Backup written: {b}")

def ensure_line_after(pattern: str, insert: str, text: str) -> str:
    if insert in text:
        return text
    m = re.search(pattern, text, flags=re.MULTILINE)
    if not m:
        raise SystemExit(f"Could not find insertion point pattern: {pattern}")
    idx = m.end()
    return text[:idx] + "\n" + insert + text[idx:]

def patch_urls():
    backup(URLS_PY)
    txt = URLS_PY.read_text(encoding="utf-8")

    insert = '    path("system-admin/run-globals/", views.run_globals, name="run_globals"),'
    if insert not in txt:
        txt = ensure_line_after(
            r'^\s*path\("system-admin/",\s*views\.system_admin_home.*\)\s*,\s*$',
            insert,
            txt
        )

    URLS_PY.write_text(txt, encoding="utf-8")
    print(f"Patched: {URLS_PY}")

def patch_views():
    backup(VIEWS_PY)
    txt = VIEWS_PY.read_text(encoding="utf-8")

    if "from django.db import transaction" not in txt:
        txt = ensure_line_after(
            r"^from django\.contrib import messages\s*$",
            "from django.db import transaction",
            txt,
        )

    if "def run_globals(" in txt:
        VIEWS_PY.write_text(txt, encoding="utf-8")
        print(f"Views already contain run_globals: {VIEWS_PY}")
        return

    view_code = r'''

@login_required
def run_globals(request):
    """
    System Admin → Run Globals (v1):
      - No run dropdown (v2 feature)
      - Two sections:
          1) Global variables (apply across all fuels): exchange rate + levies (+ future globals)
          2) Fuel-specific globals: density + platts FOB per fuel
    Storage:
      - ERGlobalSettings: singleton row (id=1)
      - FuelGlobalSettings: one row per FuelProduct
    """
    from decimal import Decimal, InvalidOperation
    from django.apps import apps

    ERGlobalSettings = apps.get_model("er_pricing", "ERGlobalSettings")
    FuelGlobalSettings = apps.get_model("er_pricing", "FuelGlobalSettings")
    fuels = FuelProduct.objects.all().order_by("name")

    g, _ = ERGlobalSettings.objects.get_or_create(id=1)

    fgs_map = {}
    for f in fuels:
        obj, _ = FuelGlobalSettings.objects.get_or_create(fuel=f)
        fgs_map[f.id] = obj

    def editable_fields(model_obj):
        out = []
        for f in model_obj._meta.fields:
            if f.name in ("id",):
                continue
            if f.is_relation:
                continue
            out.append((f.name, f.get_internal_type()))
        return out

    global_fields = editable_fields(g)
    fuel_fields = editable_fields(next(iter(fgs_map.values()))) if fgs_map else []

    if request.method == "POST":
        ok = True

        def parse_value(raw: str, ftype: str):
            raw = (raw or "").strip()
            if raw == "":
                return None
            if ftype in ("DecimalField", "FloatField", "IntegerField", "BigIntegerField",
                         "SmallIntegerField", "PositiveIntegerField"):
                try:
                    return Decimal(raw)
                except (InvalidOperation, ValueError):
                    raise
            return raw

        try:
            with transaction.atomic():
                dirty_g = []
                for fname, ftype in global_fields:
                    key = f"global__{fname}"
                    if key not in request.POST:
                        continue
                    raw = request.POST.get(key, "")
                    try:
                        val = parse_value(raw, ftype)
                    except Exception:
                        messages.error(request, f"Invalid number for Global field: {fname} = {raw}")
                        ok = False
                        break
                    if val is None:
                        continue
                    setattr(g, fname, val)
                    dirty_g.append(fname)

                if ok and dirty_g:
                    g.save(update_fields=dirty_g)

                if ok:
                    for fuel in fuels:
                        obj = fgs_map.get(fuel.id)
                        if not obj:
                            continue
                        dirty = []
                        for fname, ftype in fuel_fields:
                            key = f"fuel__{fuel.id}__{fname}"
                            if key not in request.POST:
                                continue
                            raw = request.POST.get(key, "")
                            try:
                                val = parse_value(raw, ftype)
                            except Exception:
                                messages.error(request, f"Invalid number for {fuel.code} field: {fname} = {raw}")
                                ok = False
                                break
                            if val is None:
                                continue
                            setattr(obj, fname, val)
                            dirty.append(fname)
                        if not ok:
                            break
                        if dirty:
                            obj.save(update_fields=dirty)

        except Exception as e:
            messages.error(request, f"Failed to save globals: {e}")
            ok = False

        if ok:
            messages.success(request, "Run Globals saved.")
            return redirect("er_pricing:run_globals")

    return render(request, "er_pricing/run_globals.html", {
        "global_obj": g,
        "global_fields": global_fields,
        "fuels": fuels,
        "fuel_globals": fgs_map,
        "fuel_fields": fuel_fields,
    })
'''
    txt = txt.rstrip() + "\n" + view_code + "\n"
    VIEWS_PY.write_text(txt, encoding="utf-8")
    print(f"Patched: {VIEWS_PY}")
def patch_system_admin_home_button():
    if not SYSADMIN_HOME.exists():
        print(f"SKIP: {SYSADMIN_HOME} not found")
        return
    backup(SYSADMIN_HOME)
    txt = SYSADMIN_HOME.read_text(encoding="utf-8")

    if "er_pricing:run_globals" in txt:
        print("System admin home already links to run_globals.")
        return

    pattern = r'(<a[^>]+href="\{\%\s*url\s+\'er_pricing:system_admin_routes\'\s*\%\}[^"]*"[^>]*>Open Supplier-Routes[^<]*</a>)'
    m = re.search(pattern, txt)
    if m:
        insertion = m.group(1) + '\n        <a class="btn btn-light" href="{% url \'er_pricing:run_globals\' %}">Run Globals →</a>'
        txt = re.sub(pattern, insertion, txt, count=1)
        SYSADMIN_HOME.write_text(txt, encoding="utf-8")
        print(f"Patched: {SYSADMIN_HOME}")
        return

    txt += '\n<div style="margin-top:12px;"><a class="btn btn-light" href="{% url \'er_pricing:run_globals\' %}">Run Globals →</a></div>\n'
    SYSADMIN_HOME.write_text(txt, encoding="utf-8")
    print(f"Patched (fallback append): {SYSADMIN_HOME}")

def write_template():
    TEMPL_DIR.mkdir(parents=True, exist_ok=True)
    if RUN_GLOBALS_TPL.exists():
        backup(RUN_GLOBALS_TPL)

    RUN_GLOBALS_TPL.write_text(
        """{% extends "core/base.html" %}
{% load er_extras %}
{% block title %}Run Globals{% endblock %}

{% block content %}
<div class="container" style="max-width: 1200px;">
  <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:12px; margin:18px 0;">
    <div>
      <h1 style="margin:0;">Run Globals</h1>
      <div style="opacity:.8; margin-top:6px;">
        Version 1: no run selector (per-run globals come in v2).
      </div>
    </div>
    <div style="display:flex; gap:10px;">
      <a class="btn btn-light" href="{% url 'er_pricing:system_admin_home' %}">← Back</a>
    </div>
  </div>

  <form method="post">
    {% csrf_token %}

    <div class="card" style="padding:14px; margin-bottom:14px;">
      <h3 style="margin:0 0 8px 0;">1) Global variables (apply across all fuels)</h3>
      <div style="opacity:.75; margin-bottom:10px;">
        Example: Exchange rate, levies (and more later).
      </div>

      <div style="display:grid; grid-template-columns: 1fr 1fr; gap:12px;">
        {% for fname, ftype in global_fields %}
          <div>
            <div style="font-size:13px; opacity:.85; margin-bottom:6px;"><b>{{ fname }}</b></div>
            <input type="text"
                   name="global__{{ fname }}"
                   value="{{ global_obj|getattr:fname }}"
                   style="width:100%; padding:8px;" />
          </div>
        {% empty %}
          <div style="opacity:.8;">No editable global fields found.</div>
        {% endfor %}
      </div>
    </div>

    <div class="card" style="padding:14px;">
      <h3 style="margin:0 0 8px 0;">2) Fuel-specific global variables</h3>
      <div style="opacity:.75; margin-bottom:10px;">
        Example: density and platts price per fuel.
      </div>

      <div style="overflow:auto;">
        <table class="table" style="width:100%; border-collapse:collapse; min-width:900px;">
          <thead>
            <tr style="background:#f4f6f8;">
              <th style="text-align:left; padding:10px;">Fuel</th>
              {% for fname, ftype in fuel_fields %}
                <th style="text-align:left; padding:10px;">{{ fname }}</th>
              {% endfor %}
            </tr>
          </thead>
          <tbody>
            {% for fuel in fuels %}
              <tr style="border-top:1px solid #e6e8eb;">
                <td style="padding:10px;">
                  <b>{{ fuel.code }}</b> — {{ fuel.name }}
                </td>
                {% for fname, ftype in fuel_fields %}
                  <td style="padding:10px;">
                    <input type="text"
                           name="fuel__{{ fuel.id }}__{{ fname }}"
                           value="{{ fuel_globals|get_item:fuel.id|getattr:fname }}"
                           style="width:160px; padding:6px;" />
                  </td>
                {% endfor %}
              </tr>
            {% empty %}
              <tr><td style="padding:10px; opacity:.8;">No fuels found.</td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>

    <div style="display:flex; gap:10px; margin-top:12px;">
      <button class="btn btn-primary" type="submit">Save Globals</button>
      <a class="btn btn-light" href="{% url 'er_pricing:system_admin_home' %}">Cancel</a>
    </div>

    <div style="opacity:.7; margin-top:10px; font-size:13px;">
      Tip: numbers only (e.g. 1036.2494, 0.74). Blank means “leave as-is”.
    </div>
  </form>
</div>
{% endblock %}
""",
        encoding="utf-8"
    )
    print(f"Wrote template: {RUN_GLOBALS_TPL}")

def main():
    patch_urls()
    patch_views()
    patch_system_admin_home_button()
    write_template()
    print("DONE: Run Globals page wired (URL + view + template).")

if __name__ == "__main__":
    main()