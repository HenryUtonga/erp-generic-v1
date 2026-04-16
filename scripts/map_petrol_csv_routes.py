#!/usr/bin/env python3
import csv
import re
import subprocess
from difflib import get_close_matches

CSV_PATH = "/opt/workflow/data/er_pricing/run2_negotiated_routes-Petrol.csv"

def norm(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = s.replace("–", "-").replace("—", "-")
    s = re.sub(r"\s*-\s*", "-", s)
    return s

def read_supplier_route_rows(csv_path: str):
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))

    suppliers = rows[2]   # row 3
    routes = rows[8]      # row 9

    pairs = []
    for idx in range(1, min(len(suppliers), len(routes))):
        sup = suppliers[idx].strip()
        rte = routes[idx].strip()
        if not sup and not rte:
            continue
        if norm(rte) == "weighted":
            continue
        pairs.append((idx, sup, rte))
    return pairs

def fetch_db_routes_petrol():
    sql = """
SELECT
  r.id,
  s.name,
  r.route_name,
  r.excel_column,
  r.active
FROM er_pricing_route r
JOIN er_pricing_fuelproduct fp ON fp.id=r.fuel_id
JOIN er_pricing_supplier s ON s.id=r.supplier_id
WHERE fp.code='PETROL'
ORDER BY r.id;
""".strip()

    cmd = [
        "sudo", "docker", "compose", "exec", "-T", "db",
        "bash", "-lc",
        # Use | delimiter to avoid any tab escaping issues
        f'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -P pager=off -At -F "|" -c "{sql}"'
    ]

    out = subprocess.check_output(cmd, text=True)

    routes = []
    for line in out.strip().splitlines():
        # Skip any unexpected lines
        if "|" not in line:
            continue
        parts = line.split("|")
        if len(parts) != 5:
            continue
        rid, sname, rname, excel_col, active = parts
        routes.append({
            "route_id": int(rid),
            "supplier_name": sname,
            "route_name": rname,
            "excel_column": excel_col or "",
            "active": active,
            "key_norm": norm(sname) + "||" + norm(rname),
        })

    return routes

def main():
    pairs = read_supplier_route_rows(CSV_PATH)
    db_routes = fetch_db_routes_petrol()
    db_by_key = {r["key_norm"]: r for r in db_routes}
    all_db_keys = list(db_by_key.keys())

    print("CSV column -> DB route mapping (PETROL)")
    print("----------------------------------------------------------------------------------------")
    print("col# | CSV supplier          | CSV route          | route_id | DB supplier     | DB route_name   | excel_col")
    print("----------------------------------------------------------------------------------------")

    missing = []
    for col_idx, sup, rte in pairs:
        key = norm(sup) + "||" + norm(rte)
        hit = db_by_key.get(key)

        if hit:
            print(f"{col_idx:>4} | {sup:<20} | {rte:<18} | {hit['route_id']:>7} | {hit['supplier_name']:<13} | {hit['route_name']:<13} | {hit['excel_column']}")
        else:
            # Suggest closest match within same supplier first
            candidates = [r for r in db_routes if norm(r["supplier_name"]) == norm(sup)]
            cand_keys = [c["key_norm"] for c in candidates] or all_db_keys

            suggestion = get_close_matches(key, cand_keys, n=1, cutoff=0.0)[0]
            sug = db_by_key.get(suggestion)

            missing.append((col_idx, sup, rte, sug))
            print(f"{col_idx:>4} | {sup:<20} | {rte:<18} |  MISSING | -> suggest: {sug['route_id']} / {sug['supplier_name']} / {sug['route_name']} / {sug['excel_column']}")

    print("\n----------------------------------------------------------------------------------------")
    if missing:
        print("MISMATCHES FOUND:")
        for col_idx, sup, rte, sug in missing:
            print(f"- col {col_idx}: CSV ({sup} + {rte}) not found. Suggested DB: {sug['route_id']} ({sug['supplier_name']} + {sug['route_name']}) excel_col={sug['excel_column']}")
    else:
        print("All CSV columns matched to DB routes ✅")

if __name__ == "__main__":
    main()
