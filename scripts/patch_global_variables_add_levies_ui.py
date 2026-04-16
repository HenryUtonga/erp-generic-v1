#!/usr/bin/env python3
from pathlib import Path
from datetime import datetime
import re

ROOT = Path("/opt/workflow/django")
BACKUP_DIR = Path("/opt/workflow/backups")

URLS_PY = ROOT / "er_pricing" / "urls.py"
VIEWS_PY = ROOT / "er_pricing" / "views.py"
TPL_DIR = ROOT / "er_pricing" / "templates" / "er_pricing"
TPL_FILE = TPL_DIR / "global_variables.html"


def backup_file(path: Path):
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = BACKUP_DIR / f"{path.name}.bak_{ts}"
    dst.write_text(path.read_text(), encoding="utf-8")
    print(f"Backup written: {dst}")


def patch_urls():
    text = URLS_PY.read_text(encoding="utf-8")

    line = '    path("system-admin/global-variables/", views.global_variables, name="global_variables"),\n'
    if line in text:
        print("URL already exists.")
        return

    insert_point = text.find("path(\"system-admin/\",")
    insert_point = text.find("\n", insert_point) + 1

    new_text = text[:insert_point] + line + text[insert_point:]

    backup_file(URLS_PY)
    URLS_PY.write_text(new_text, encoding="utf-8")
    print("Added Global Variables URL.")


def patch_views():
    text = VIEWS_PY.read_text(encoding="utf-8")

    if "def global_variables(" in text:
        print("View already exists.")
        return

    view_code = """

@login_required
def global_variables(request):
    from decimal import Decimal, InvalidOperation
    from .models import ERGlobalSettings, FuelGlobalSettings, FuelProduct

    gs, _ = ERGlobalSettings.objects.get_or_create(id=1)

    fuels = FuelProduct.objects.all().order_by("name")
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

        ex = request.POST.get("exchange_rate", "").strip()
        if ex:
            try:
                gs.exchange_rate = Decimal(ex)
            except (InvalidOperation, ValueError):
                ok = False
                messages.error(request, f"Invalid exchange rate: {ex}")

        for f, fs in frows:
            prefix = f"{f.code}__"

            for field in ["density", "platts_fob_usd_mt"]:
                raw = request.POST.get(prefix + field, "").strip()
                if raw:
                    try:
                        setattr(fs, field, Decimal(raw))
                    except:
                        ok = False

            for field, _ in levy_fields:
                raw = request.POST.get(prefix + field, "").strip()
                if raw:
                    try:
                        setattr(fs, field, Decimal(raw))
                    except:
                        ok = False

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
            "frows": frows,
            "levy_fields": levy_fields,
        },
    )
"""

    backup_file(VIEWS_PY)
    VIEWS_PY.write_text(text + view_code, encoding="utf-8")
    print("Added global_variables view.")


def write_template():
    TPL_DIR.mkdir(parents=True, exist_ok=True)

    html = """{% extends "core/base.html" %}
{% load er_extras %}
{% block title %}Global Variables{% endblock %}

{% block content %}
<div class="container" style="max-width: 1200px;">
<h1>Global Variables</h1>

<form method="post">
{% csrf_token %}

<h3>Exchange Rate</h3>
<input type="text" name="exchange_rate" value="{{ gs.exchange_rate }}" style="width:200px;">

<h3>Levies</h3>
<table class="table">
<tr>
<th>Item</th>
{% for fuel, fs in frows %}
<th>{{ fuel.code }}</th>
{% endfor %}
</tr>

{% for field,label in levy_fields %}
<tr>
<td>{{ label }}</td>
{% for fuel, fs in frows %}
<td>
<input type="text" name="{{ fuel.code }}__{{ field }}" value="{{ fs|getattr:field }}">
</td>
{% endfor %}
</tr>
{% endfor %}
</table>

<h3>Fuel Specific</h3>
<table class="table">
<tr>
<th>Fuel</th>
<th>Density</th>
<th>Platts FOB</th>
</tr>

{% for fuel, fs in frows %}
<tr>
<td>{{ fuel.code }}</td>
<td><input type="text" name="{{ fuel.code }}__density" value="{{ fs.density }}"></td>
<td><input type="text" name="{{ fuel.code }}__platts_fob_usd_mt" value="{{ fs.platts_fob_usd_mt }}"></td>
</tr>
{% endfor %}
</table>

<button type="submit" class="btn btn-primary">Save</button>
</form>
</div>
{% endblock %}
"""

    TPL_FILE.write_text(html, encoding="utf-8")
    print("Created global_variables template.")


def main():
    patch_urls()
    patch_views()
    write_template()
    print("DONE. Restart container.")


if __name__ == "__main__":
    main()
