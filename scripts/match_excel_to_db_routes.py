import os
import re
from openpyxl import load_workbook

# Django bootstrap
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()

from er_pricing.models import Route, FuelProduct  # noqa

EXCEL_PATH = "/tmp/run2_negotiated_routes.xlsx"

SUPPLIER_ROW = 3
ROUTE_ROW = 9
QUAL_ROW = 10

def norm(s):
    if s is None:
        return ""
    s = str(s).strip()
    s = re.sub(r"\s+", " ", s)
    return s.lower()

def norm_route_name(s):
    if s is None:
        return ""
    s = str(s).strip()
    s = re.sub(r"\s+", " ", s)
    s = s.replace(" -", "-").replace("- ", "-")
    return s.lower()

wb = load_workbook(EXCEL_PATH, data_only=True)
ws = wb[wb.sheetnames[0]]

last_col = 1
for c in range(1, ws.max_column + 1):
    v = ws.cell(row=ROUTE_ROW, column=c).value
    if v is not None and str(v).strip():
        last_col = c

gasoil = FuelProduct.objects.get(code="GASOIL")
routes = Route.objects.filter(fuel=gasoil).select_related("supplier")

db_rows = []
for r in routes:
    supplier_name = r.supplier.name if r.supplier else "NO_SUPPLIER"
    db_rows.append({
        "route_id": r.id,
        "route_name_n": norm_route_name(r.route_name or ""),
        "supplier_name": supplier_name,
        "supplier_n": norm(supplier_name),
        "transport_mode": r.transport_mode or "",
        "transport_n": norm(r.transport_mode or ""),
    })

def find_matches(ex_supplier, ex_route, ex_qual):
    ex_supplier_n = norm(ex_supplier)
    ex_route_n = norm_route_name(ex_route)
    ex_qual_n = norm(ex_qual)

    candidates = [d for d in db_rows if d["route_name_n"] == ex_route_n]

    if ex_supplier_n:
        candidates = [d for d in candidates if d["supplier_n"] == ex_supplier_n]

    if ex_qual_n:
        narrowed = [d for d in candidates if d["transport_n"] == ex_qual_n]
        if narrowed:
            candidates = narrowed

    return candidates

print("=== EXCEL COLUMN -> DB ROUTE MATCH REPORT (GASOIL) ===")
print("excel_col | supplier | route_code | qualifier | match_status | matches")
print("-" * 120)

matched = 0
ambiguous = 0
unmatched = 0

for c in range(1, last_col + 1):
    ex_route = ws.cell(row=ROUTE_ROW, column=c).value
    if not ex_route or not str(ex_route).strip():
        continue

    ex_supplier = ws.cell(row=SUPPLIER_ROW, column=c).value
    ex_qual = ws.cell(row=QUAL_ROW, column=c).value

    matches = find_matches(ex_supplier, ex_route, ex_qual)

    if len(matches) == 0:
        status = "NO_MATCH"
        unmatched += 1
        match_str = ""
    elif len(matches) == 1:
        status = "OK"
        matched += 1
        m = matches[0]
        match_str = f"{m['route_id']}:{m['supplier_name']}:{m['transport_mode']}"
    else:
        status = f"AMBIGUOUS({len(matches)})"
        ambiguous += 1
        match_str = ", ".join(
            f"{m['route_id']}:{m['supplier_name']}:{m['transport_mode']}"
            for m in matches
        )

    print(f"{c:>8} | {str(ex_supplier):<15} | {str(ex_route):<10} | {str(ex_qual):<12} | {status:<12} | {match_str}")

print("\n=== SUMMARY ===")
print(f"Matched OK: {matched}")
print(f"Ambiguous : {ambiguous}")
print(f"No match  : {unmatched}")
EOF
