#!/usr/bin/env bash
set -euo pipefail

cd /opt/workflow

# Excel already copied into container:
XLSX_IN_CONTAINER="/tmp/er_pricing_uploads/run2_negotiated_routes.xlsx"

sudo docker compose exec -T web sh -lc "python manage.py shell -c '
from decimal import Decimal
import re

try:
    import openpyxl
except Exception as e:
    raise SystemExit(f\"ERROR: openpyxl not available in container: {e}\")

from er_pricing.models import (
    FuelProduct, Route, Supplier,
    NegotiationSet, RouteNegotiatedValue
)
from er_pricing.views import TERM_KEYS

# ---------- helpers ----------
def norm(s):
    s = \"\" if s is None else str(s)
    s = s.strip().lower()
    s = re.sub(r\"\\s+\", \" \", s)
    s = s.replace(\"–\",\"-\").replace(\"—\",\"-\")
    s = re.sub(r\"[^a-z0-9%/()\\- .]\", \"\", s)
    return s

def to_decimal(v):
    if v is None or (isinstance(v,str) and v.strip()==\"\"):
        return Decimal(\"0\")
    # excel floats -> keep safely
    if isinstance(v,(int,)):
        return Decimal(v)
    if isinstance(v,(float,)):
        return Decimal(str(v))
    # string
    return Decimal(str(v).replace(\",\",\"\"))

# Map Excel row labels -> TERM_KEYS key
label_to_key = {
  norm(\"Ex-Tank Margin\"): \"ex_tank_margin_usd_mt\",
  norm(\"Storage loss (%)\"): \"storage_loss_pct\",
  norm(\"Handling (US$/M3)\"): \"handling_usd_m3\",
  norm(\"RAIL US$ Tonne\"): \"rail_usd_tonne\",
  norm(\"Railage (Chil-Chpk) (tpl)\"): \"railage_chil_chpk_tpl\",
  norm(\"Railage (BT-LL) (MK/tonne)\"): \"railage_bt_ll_mk_tonne\",
  norm(\"Road (forex)US$/M3\"): \"road_forex_usd_m3\",
  norm(\"Road (forex) US$/M3\"): \"road_forex_usd_m3\",
  norm(\"Road (tpl)\"): \"road_tpl\",
  norm(\"Clearing / handling Charge(tpl)\"): \"clearing_handling_tpl\",
  norm(\"Rail loss (%)\"): \"rail_loss_pct\",
  norm(\"ROAD loss (%)\"): \"road_loss_pct\",
  norm(\"Road loss (%)\"): \"road_loss_pct\",
  norm(\"DUTY\"): \"duty_tpl\",
  norm(\"DUTY (tpl)\"): \"duty_tpl\",
  norm(\"EXCISE DUTY\"): \"excise_duty_tpl\",
  norm(\"EXCISE DUTY (tpl)\"): \"excise_duty_tpl\",
  norm(\"ROUTE SHARE\"): \"route_share_pct\",
  norm(\"ROUTE SHARE (%)\"): \"route_share_pct\",
  norm(\"DEEMED IBLC LILONGWE\"): \"deemed_iblc_tpl\",
  norm(\"DEEMED IBLC LILONGWE tpl\"): \"deemed_iblc_tpl\",
}

term_keys = set(k for k,_ in TERM_KEYS)

# ---------- load workbook ----------
wb = openpyxl.load_workbook(\"%s\", data_only=True)
ws = wb[wb.sheetnames[0]]

# This sheet structure (as seen earlier):
# row 3 => supplier per column
# row 9 => route_name per column
supplier_row = 3
route_row = 9

# Detect candidate columns: those with a route name in row 9 and supplier in row 3
cols = []
for c in range(2, ws.max_column+1):
    sup = ws.cell(supplier_row, c).value
    rte = ws.cell(route_row, c).value
    if sup and rte:
        cols.append((c, str(sup).strip(), str(rte).strip()))

if not cols:
    raise SystemExit(\"ERROR: No supplier/route columns detected (row3/row9).\")

# Determine fuel from sheet name/known values: this file appears PETROL.
# We force PETROL for safety (can extend later).
fuel = FuelProduct.objects.get(code=\"PETROL\")

# NegotiationSet to write into: active first
ns = (NegotiationSet.objects.filter(is_active=True).order_by(\"-valid_from\").first()
      or NegotiationSet.objects.order_by(\"-valid_from\").first())
if not ns:
    raise SystemExit(\"ERROR: No NegotiationSet exists.\")

print(\"Using NegotiationSet:\", ns.id, ns.valid_from, \"active=\", ns.is_active)
print(\"Fuel:\", fuel.code)
print(\"Detected columns:\", len(cols))

# Build a quick cache of routes for matching
routes = list(Route.objects.filter(fuel=fuel).select_related(\"supplier\"))
def find_route(supplier_name, route_name):
    nsup = norm(supplier_name)
    nrte = norm(route_name)

    # exact-ish match first
    for r in routes:
        if norm(r.supplier.name) == nsup and norm(r.route_name) == nrte:
            return r

    # relaxed route match (sometimes case/hyphen differences)
    for r in routes:
        if norm(r.supplier.name) == nsup:
            if norm(r.route_name).replace(\" \",\"\") == nrte.replace(\" \",\"\"):
                return r

    # last resort: contains
    for r in routes:
        if norm(r.supplier.name) == nsup and (nrte in norm(r.route_name) or norm(r.route_name) in nrte):
            return r

    return None

# Locate negotiated rows by scanning col A
row_map = {}  # key -> row_index
for r in range(1, ws.max_row+1):
    lbl = ws.cell(r, 1).value
    if not lbl:
        continue
    n = norm(lbl)
    if n in label_to_key:
        k = label_to_key[n]
        if k in term_keys:
            row_map[k] = r

missing_rows = [k for k in term_keys if k not in row_map]
print(\"Rows found for negotiated keys:\", len(row_map))
if missing_rows:
    print(\"WARNING: These TERM_KEYS rows not found in Excel:\", missing_rows)

# Upsert values
written = 0
unmatched_cols = []

for c, sup_name, rte_name in cols:
    route = find_route(sup_name, rte_name)
    if not route:
        unmatched_cols.append((c, sup_name, rte_name))
        continue

    for k in term_keys:
        if k not in row_map:
            continue
        r = row_map[k]
        val = to_decimal(ws.cell(r, c).value)
        obj, created = RouteNegotiatedValue.objects.update_or_create(
            negotiation_set=ns,
            route=route,
            key=k,
            defaults={\"value\": val},
        )
        if not created and obj.value != val:
            obj.value = val
            obj.save(update_fields=[\"value\"])
        written += 1

print(\"DONE. negotiated values written:\", written)
if unmatched_cols:
    print(\"WARNING: Could not match these supplier/route columns to Route rows:\")
    for c, s, r in unmatched_cols[:50]:
        print(\"  col\", c, \"supplier=\", s, \"route=\", r)
    print(\"Unmatched columns count:\", len(unmatched_cols))
' 1>&2" % XLSX_IN_CONTAINER
