#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
from datetime import datetime
import re

ROOT = Path("/opt/workflow/django")
BACKUP_DIR = Path("/opt/workflow/backups")

URLS_PY = ROOT / "er_pricing" / "urls.py"
VIEWS_PY = ROOT / "er_pricing" / "views.py"
TPL_DIR = ROOT / "er_pricing" / "templates" / "er_pricing"
TPL_FILE = TPL_DIR / "global_variables.html"


def backup_file(path: Path) -> None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = BACKUP_DIR / f"{path.name}.bak_{ts}"
    dst.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Backup written: {dst}")


def patch_urls() -> None:
    if not URLS_PY.exists():
        raise SystemExit(f"Missing: {URLS_PY}")

    text = URLS_PY.read_text(encoding="utf-8")

    # Add URL if missing
    insert_line = '    path("system-admin/global-variables/", views.global_variables, name="global_variables"),\n'
    if insert_line in text:
        print("urls.py: Global Variables route already present.")
        return

    # Put right after system-admin/ home route if possible
    m = re.search(r'path\("system-admin/",\s*views\.system_admin_home.*\)\s*,\s*\n', text)
    if m:
        new_text = text[:m.end()] + insert_line + text[m.end():]
    else:
        # fallback: insert before runs/ section
        m2 = re.search(r"\n\s*# Runs\s*\n", text)
        if not m2:
            raise SystemExit("urls.py: could not find insertion point.")
        new_text = text[:m2.start()] + insert_line + text[m2.start():]

    backup_file(URLS_PY)
    URLS_PY.write_text(new_text, encoding="utf-8")
    print("Patched: urls.py (added Global Variables route)")


def patch_views() -> None:
    if not VIEWS_PY.exists():
        raise SystemExit(f"Missing: {VIEWS_PY}")
    text = VIEWS_PY.read_text(encoding="utf-8")

    if re.search(r"(?m)^def\s+global_variables\(", text):
        print("views.py: global_variables() already exists. Skipping view insert.")
        return

    view_code = r'''
@login_required
def global_variables(request):
    """
    V1 Global Variables admin page:
      - ERGlobalSettings (system-wide): exchange_rate
      - FuelGlobalSettings (per fuel): density, platts_fob_usd_mt, levies/margins ac19..ac27/ac36/ac38..ac40/ac42
    NOTE: Not per-run in v1.
    """
    from decimal import Decimal, InvalidOperation
    from .models import ERGlobalSettings, FuelGlobalSettings, FuelProduct

    # singleton globals
    gs, _ = ERGlobalSettings.objects.get_or_create(id=1)

    fuels = FuelProduct.objects.all().order_by("name")

    # one row per fuel
    frows = []
    for f in fuels:
        fs, _ = FuelGlobalSettings.objects.get_or_create(fuel=f)
        frows.append((f, fs))

    levy_fields = [
        ("ac19", "Energy Regulatory Levy"),
        ("ac20", "Road Levy"),
        ("ac21", "MBS Cess"),
        ("ac22", "Rural Electrification Levy"),
        ("ac23", "SFR Levy"),
        ("ac24", "Distribution Fund"),
        ("ac25", "Carbon Levy"),
        ("ac26", "IBLC Recovery"),
        ("ac27", "Under Recovery"),
        ("ac36", "Importer Margin"),
        ("ac38", "Wholesale Add-on 1"),
        ("ac39", "Wholesale Add-on 2"),
        ("ac40", "Gross Margin"),
        ("ac42", "Retail Margin"),
    ]

    if request.method == "POST":
        ok = True

        # Exchange rate
        ex = (request.POST.get("exchange_rate") or "").strip()
        if ex != "":
            try:
                gs.exchange_rate = Decimal(ex)
            except (InvalidOperation, ValueError):
                ok = False
                messages.error(request, f"Invalid exchange rate: {ex}")

        # Per-fuel globals
        for f, fs in frows:
            prefix = f"{f.code}__"

            # density + platts
            for key in ["density", "platts_fob_usd_mt"]:
                raw = (request.POST.get(prefix + key) or "").strip()
                if raw == "":
                    continue
                try:
                    setattr(fs, key, Decimal(raw))
                except (InvalidOperation, ValueError):
                    ok = False
                    messages.error(request, f"Invalid {f.code} {key}: {raw}")

            # levies/margins
            for field, _label in levy_fields:
                raw = (request.POST.get(prefix + field) or "").strip()
                if raw == "":
                    continue
                try:
                    setattr(fs, field, Decimal(raw))
                except (InvalidOperation, ValueError):
                    ok = False
                    messages.error(request, f"Invalid {f.code} {field}: {raw}")

            if ok:
                fs.save()

        if ok:
            gs.save()
            messages.success(request, "Global Variables saved.")
            return redirect("er_pricing:global_variables")

    return render(
        request,
        "er_pricing/global_variables.html",
        {
            "gs": gs,
            "frows": frows,   # list of (FuelProduct, FuelGlobalSettings)
            "levy_fields": levy_fields,
        },
    )
'''.lstrip("\n")

    # Insert view near system_admin_home if present; else append to end
    m = re.search(r"(?ms)^def\s+system_admin_home\(.*?\n(?=def\s|\Z)", text)
    if m:
        insert_at = m.end()
        new_text = text[:insert_at] + "\n\n" + view_code + "\n\n" + text[insert_at:]
    else:
        new_text = text + "\n\n" + view_code + "\n"

    backup_file(VIEWS_PY)
    VIEWS_PY.write_text(new_text, encoding="utf-8")
    print("Patched: views.py (added global_variables view)")


def write_template() -> None:
    TPL_DIR.mkdir(parents=True, exist_ok=True)

    html = """{% extends "core/base.html" %}
{% load global_vars_extras %}
{% block title %}Global Variables{% endblock %}

{% block content %}
<div class="container" style="max-width: 1200px;">
  <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:12px; margin:18px 0;">
    <div>
      <h1 style="margin:0;">Global Variables</h1>
      <div style="opacity:.8; margin-top:6px;">
        System-wide values (v1: not per-run)
      </div>
    </div>
    <div style="display:flex; gap:10px;">
      <a class="btn btn-light" href="{% url 'er_pricing:system_admin_home' %}">← Back</a>
    </div>
  </div>

  <form method="post">
    {% csrf_token %}

    <div class="card" style="padding:14px; margin-bottom:14px;">
      <h3 style="margin:0 0 10px 0;">1) Global variables (apply across all fuels)</h3>

      <div style="display:flex; gap:12px; align-items:center; flex-wrap:wrap;">
        <div style="min-width:260px;">
          <label style="display:block; font-weight:600; margin-bottom:6px;">Exchange rate (MWK per 1 USD)</label>
          <input type="text" name="exchange_rate" value="{{ gs.exchange_rate }}" style="width:260px; padding:8px;">
        </div>
      </div>

      <div style="margin-top:16px;">
        <h4 style="margin:0 0 10px 0;">Levies</h4>
        <div style="opacity:.75; font-size:13px; margin-bottom:10px;">
          Stored per fuel (same structure as the old Levies page). Leave blank to keep current value.
        </div>

        <div style="overflow:auto; border:1px solid #e6e8eb; border-radius:8px;">
          <table class="table" style="width:100%; border-collapse:collapse; min-width:980px;">
            <thead>
              <tr style="background:#f4f6f8;">
                <th style="text-align:left; padding:10px; width:260px;">Item</th>
                {% for fuel, fs in frows %}
                  <th style="text-align:left; padding:10px;">{{ fuel.code }}</th>
                {% endfor %}
              </tr>
            </thead>
            <tbody>
              {% for field,label in levy_fields %}
              <tr style="border-top:1px solid #e6e8eb;">
                <td style="padding:10px;"><b>{{ label }}</b> <span style="opacity:.7;">({{ field|upper }})</span></td>
                {% for fuel, fs in frows %}
                  <td style="padding:10px;">
                    <input type="text"
                           name="{{ fuel.code }}__{{ field }}"
                           value="{{ fs|attr:field }}"
                           style="width:160px; padding:6px;">
                  </td>
                {% endfor %}
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="card" style="padding:14px;">
      <h3 style="margin:0 0 10px 0;">2) Fuel specific variables</h3>

      <div style="overflow:auto; border:1px solid #e6e8eb; border-radius:8px;">
        <table class="table" style="width:100%; border-collapse:collapse; min-width:900px;">
          <thead>
            <tr style="background:#f4f6f8;">
              <th style="text-align:left; padding:10px;">Fuel</th>
              <th style="text-align:left; padding:10px;">Density</th>
              <th style="text-align:left; padding:10px;">Platts FOB (USD/MT)</th>
            </tr>
          </thead>
          <tbody>
            {% for fuel, fs in frows %}
            <tr style="border-top:1px solid #e6e8eb;">
              <td style="padding:10px;"><b>{{ fuel.code }}</b> — {{ fuel.name }}</td>
              <td style="padding:10px;">
                <input type="text" name="{{ fuel.code }}__density" value="{{ fs.density }}" style="width:180px; padding:6px;">
              </td>
              <td style="padding:10px;">
                <input type="text" name="{{ fuel.code }}__platts_fob_usd_mt" value="{{ fs.platts_fob_usd_mt }}" style="width:200px; padding:6px;">
              </td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>

    <div style="display:flex; gap:10px; margin-top:12px;">
      <button class="btn btn-primary" type="submit">Save</button>
      <a class="btn btn-light" href="{% url 'er_pricing:system_admin_home' %}">Cancel</a>
    </div>
  </form>
</div>
{% endblock %}
"""
    backup_file(TPL_FILE) if TPL_FILE.exists() else None
    TPL_FILE.write_text(html, encoding="utf-8")
    print(f"Wrote template: {TPL_FILE}")

    # Create minimal templatetag for attribute access
    tt_dir = ROOT / "er_pricing" / "templatetags"
    tt_dir.mkdir(parents=True, exist_ok=True)
    (tt_dir / "__init__.py").touch(exist_ok=True)

    tt_file = tt_dir / "global_vars_extras.py"
    if not tt_file.exists():
        tt_file.write_text(
            """from django import template
register = template.Library()

@register.filter(name="attr")
def attr(obj, name):
    if obj is None or not name:
        return ""
    try:
        return getattr(obj, str(name), "")
    except Exception:
        return ""
""",
            encoding="utf-8",
        )
        print(f"Created templatetag: {tt_file}")
    else:
        print("Templatetag global_vars_extras.py already exists.")


def main() -> None:
    patch_urls()
    patch_views()
    write_template()
    print("DONE. Restart web container to load changes.")


if __name__ == "__main__":
    main()