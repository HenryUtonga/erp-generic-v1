#!/usr/bin/env python3
"""
Match Run 2 GASOIL negotiated CSV routes to existing DB routes.

CSV structure (confirmed from your file):
- Row 3  (index 2): supplier names per column
- Row 9  (index 8): route_name per column
- Row 10 (index 9): transport/mode per column

DB structure (er_pricing_route):
- route_name, transport_mode, supplier_id (FK -> er_pricing_supplier.name), fuel_id (FK)

This script:
1) Extracts (supplier, route_name, transport_mode) per CSV column
2) Pulls GASOIL routes from DB (supplier_name, route_name, transport_mode, excel_column, id)
3) Normalizes and matches
4) Prints unmatched routes + best candidate suggestions
"""

import csv
import re
import subprocess
from difflib import SequenceMatcher
from collections import defaultdict

CSV_PATH = "/opt/workflow/data/er_pricing/run2_negotiated_routes.csv"

DB_USER = "workflowuser"
DB_NAME = "workflowdb"


def norm(s: str) -> str:
    """Normalize strings for matching."""
    if s is None:
        return ""
    s = str(s).strip().upper()
    # normalize common separators
    s = s.replace("&", "AND")
    # collapse whitespace
    s = re.sub(r"\s+", " ", s)
    # remove spaces, hyphens, underscores, slashes, dots
    s = re.sub(r"[ \-_/\.]", "", s)
    return s


def run_psql(sql: str) -> str:
    """
    Execute SQL inside db container using docker compose exec.
    -T disables TTY so it runs clean in scripts.
    """
    cmd = [
        "sudo", "docker", "compose", "exec", "-T",
        "db",
        "psql", "-U", DB_USER, "-d", DB_NAME,
        "-At", "-F", "\t", "-c", sql
    ]
    return subprocess.check_output(cmd, text=True)


def extract_csv_routes():
    rows = []
    with open(CSV_PATH, newline="") as f:
        reader = csv.reader(f)
        for r in reader:
            rows.append(r)

    # Safety checks
    if len(rows) < 10:
        raise SystemExit(f"CSV seems too short ({len(rows)} rows). Expected at least 10.")

    supplier_row = rows[2]   # Row 3
    route_row = rows[8]      # Row 9
    mode_row = rows[9]       # Row 10

    # Columns start at 1 because col 0 is labels
    max_cols = max(len(supplier_row), len(route_row), len(mode_row))

    csv_routes = []
    for col in range(1, max_cols):
        supplier = supplier_row[col].strip() if col < len(supplier_row) else ""
        route_name = route_row[col].strip() if col < len(route_row) else ""
        transport_mode = mode_row[col].strip() if col < len(mode_row) else ""

        # Skip totally empty columns
        if not (supplier or route_name or transport_mode):
            continue

        csv_routes.append({
            "col_index": col,
            "supplier": supplier,
            "route_name": route_name,
            "transport_mode": transport_mode,
            "k_supplier": norm(supplier),
            "k_route": norm(route_name),
            "k_mode": norm(transport_mode),
        })

    return csv_routes


def fetch_db_gasoil_routes():
    sql = """
    SELECT
        r.id,
        r.excel_column,
        s.name AS supplier_name,
        r.route_name,
        COALESCE(r.transport_mode,'') AS transport_mode
    FROM er_pricing_route r
    JOIN er_pricing_supplier s ON s.id = r.supplier_id
    JOIN er_pricing_fuelproduct f ON f.id = r.fuel_id
    WHERE f.code = 'GASOIL'
    ORDER BY r.excel_column;
    """.strip()

    out = run_psql(sql)
    db_routes = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 5:
            continue
        rid, excel_col, supplier_name, route_name, transport_mode = parts
        db_routes.append({
            "id": rid,
            "excel_column": excel_col,
            "supplier": supplier_name,
            "route_name": route_name,
            "transport_mode": transport_mode,
            "k_supplier": norm(supplier_name),
            "k_route": norm(route_name),
            "k_mode": norm(transport_mode),
        })
    return db_routes


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def main():
    csv_routes = extract_csv_routes()
    db_routes = fetch_db_gasoil_routes()

    # Index DB by exact normalized composite key
    db_by_key = {}
    for d in db_routes:
        key = (d["k_supplier"], d["k_route"], d["k_mode"])
        db_by_key[key] = d

    # Also index by supplier for suggestions
    db_by_supplier = defaultdict(list)
    for d in db_routes:
        db_by_supplier[d["k_supplier"]].append(d)

    matched = []
    unmatched = []

    for c in csv_routes:
        key = (c["k_supplier"], c["k_route"], c["k_mode"])
        if key in db_by_key:
            matched.append((c, db_by_key[key]))
        else:
            unmatched.append(c)

    print("\n==============================")
    print("RUN 2 GASOIL NEGOTIATED ROUTE MATCH REPORT")
    print("==============================")
    print(f"CSV routes found: {len(csv_routes)}")
    print(f"DB GASOIL routes scanned: {len(db_routes)}")
    print(f"Matched: {len(matched)}")
    print(f"Unmatched: {len(unmatched)}")

    if not unmatched:
        print("\n✅ All CSV routes matched existing DB routes.")
        return

    print("\n--------------------------------")
    print("UNMATCHED CSV ROUTES (need tracing / create)")
    print("--------------------------------")

    for i, c in enumerate(unmatched, 1):
        print(f"\n[{i}] CSV col #{c['col_index']}")
        print(f"    Supplier      : {c['supplier']!r}")
        print(f"    Route name     : {c['route_name']!r}")
        print(f"    Transport/mode : {c['transport_mode']!r}")

        # Suggest closest candidates
        candidates = db_by_supplier.get(c["k_supplier"], [])

        if not candidates:
            # If supplier itself doesn't match, broaden to all suppliers and suggest top 5 by supplier similarity
            scored_suppliers = []
            for d in db_routes:
                scored_suppliers.append((similarity(c["k_supplier"], d["k_supplier"]), d))
            scored_suppliers.sort(key=lambda x: x[0], reverse=True)
            print("    ⚠️ No DB routes found for this supplier (normalized). Closest suppliers/rows:")
            for score, d in scored_suppliers[:5]:
                print(f"      - score={score:.3f} | supplier={d['supplier']} | route={d['route_name']} | mode={d['transport_mode']} | excel={d['excel_column']} | id={d['id']}")
            continue

        # Score within supplier by (route_name + mode)
        scored = []
        for d in candidates:
            score_route = similarity(c["k_route"], d["k_route"])
            score_mode = similarity(c["k_mode"], d["k_mode"])
            score = (0.7 * score_route) + (0.3 * score_mode)
            scored.append((score, score_route, score_mode, d))
        scored.sort(key=lambda x: x[0], reverse=True)

        print("    Closest matches within same supplier:")
        for score, sr, sm, d in scored[:5]:
            print(f"      - score={score:.3f} (route={sr:.3f}, mode={sm:.3f}) | route={d['route_name']} | mode={d['transport_mode']} | excel={d['excel_column']} | id={d['id']}")

    print("\n==============================")
    print("NEXT ACTION")
    print("==============================")
    print("Reply with the unmatched list above. You can then:")
    print("1) Tell me which DB route each unmatched CSV route should map to (if alias), OR")
    print("2) Tell me to create new routes for the truly missing ones.")
    print("")


if __name__ == "__main__":
    main()
