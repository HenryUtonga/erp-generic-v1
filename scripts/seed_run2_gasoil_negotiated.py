#!/usr/bin/env python3
"""
Seed GASOIL negotiated values from:
  /opt/workflow/data/er_pricing/run2_negotiated_routes.csv
into:
  er_pricing_routenegotiatedvalue
for NegotiationSet id=1 (active 2023-01-01)

IMPORTANT:
- Negotiated values are NOT tied to a run; they live in NegotiationSet.
- You reminded that the 3 new routes must be usable in Run 2 (run_id=2).
  After this seeding, we will do a separate step to ensure RoutePricingInput rows
  exist for run_id=2 for route_ids (127,128,129) and are active.

DB unique constraint:
  (negotiation_set_id, route_id, key)
So we UPSERT safely.

CSV structure (confirmed):
- Row 3  (line 3 in nl): supplier names per column
- Row 9  (line 9): route_name per column
- Row 10 (line 10): transport/mode per column
- Column A from line 2 onward: keys (e.g., Ex-Tank Margin, Platt's (FOB AG), etc.)
"""

import csv
import re
import subprocess
from datetime import datetime
from decimal import Decimal, InvalidOperation


CSV_PATH = "/opt/workflow/data/er_pricing/run2_negotiated_routes.csv"

DB_USER = "workflowuser"
DB_NAME = "workflowdb"
NEGOTIATION_SET_ID = 1

NOTES = "run2_gasoil_csv_seed"


def norm(s: str) -> str:
    if s is None:
        return ""
    s = str(s).strip().upper()
    s = s.replace("&", "AND")
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[ \-_/\.]", "", s)
    return s


def run_psql_capture(sql: str) -> str:
    cmd = [
        "sudo", "docker", "compose", "exec", "-T",
        "db",
        "psql", "-U", DB_USER, "-d", DB_NAME,
        "-At", "-F", "\t", "-v", "ON_ERROR_STOP=1",
        "-c", sql
    ]
    return subprocess.check_output(cmd, text=True)


def run_psql_stdin(sql: str) -> None:
    cmd = [
        "sudo", "docker", "compose", "exec", "-T",
        "db",
        "psql", "-U", DB_USER, "-d", DB_NAME,
        "-v", "ON_ERROR_STOP=1"
    ]
    subprocess.run(cmd, input=sql, text=True, check=True)


def fetch_db_gasoil_routes():
    sql = """
    SELECT
        r.id,
        s.name AS supplier_name,
        r.route_name,
        COALESCE(r.transport_mode,'') AS transport_mode
    FROM er_pricing_route r
    JOIN er_pricing_supplier s ON s.id = r.supplier_id
    JOIN er_pricing_fuelproduct f ON f.id = r.fuel_id
    WHERE f.code = 'GASOIL';
    """.strip()

    out = run_psql_capture(sql)
    routes = {}
    for line in out.splitlines():
        rid, supplier, rname, mode = line.split("\t")
        key = (norm(supplier), norm(rname), norm(mode))
        routes[key] = int(rid)
    return routes


def parse_decimal(val: str):
    """
    Convert CSV cell to Decimal.
    - Empty / '.' / non-numeric -> None (skip insert)
    - Accepts things like '18.7542857142857'
    """
    if val is None:
        return None
    s = str(val).strip()
    if s == "" or s == ".":
        return None
    # Remove commas if any
    s = s.replace(",", "")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def read_csv_matrix():
    with open(CSV_PATH, newline="") as f:
        return list(csv.reader(f))


def main():
    rows = read_csv_matrix()
    if len(rows) < 10:
        raise SystemExit(f"CSV too short: {len(rows)} rows (expected >= 10).")

    # Header rows (0-indexed)
    supplier_row = rows[2]  # row 3 in nl - supplier names
    route_row = rows[8]     # row 9 in nl - route_name
    mode_row = rows[9]      # row 10 in nl - transport/mode

    max_cols = max(len(supplier_row), len(route_row), len(mode_row))

    # Build per-column route identity from header rows
    col_meta = {}
    for col in range(1, max_cols):
        supplier = supplier_row[col].strip() if col < len(supplier_row) else ""
        rname = route_row[col].strip() if col < len(route_row) else ""
        mode = mode_row[col].strip() if col < len(mode_row) else ""

        if not (supplier or rname or mode):
            continue

        col_meta[col] = {
            "supplier": supplier,
            "route_name": rname,
            "transport_mode": mode,
            "k": (norm(supplier), norm(rname), norm(mode)),
        }

    # Your explicit alias / create mapping decisions (route_id overrides)
    # - Alias mappings:
    #   LakeOil DAR / LLW -> route 103 (LakeOil DAR - LLW / Direct)
    #   Glencore BEI-BT / all road -> route 111 (Glencore BEI-BT / blank mode)
    #   Alfa BEI-LLW / all road -> route 114 (Alfa BEI-LLW / blank mode)
    # - Created routes:
    #   LakeOil DAR / Mzuzu -> route 127
    #   Camel DAR - LLW / Direct -> route 128
    #   TOTSA BEI-BT / normal -> route 129
    overrides = {
        (norm("LakeOil"), norm("DAR"), norm("LLW")): 103,
        (norm("Glencore"), norm("BEI-BT"), norm("all road")): 111,
        (norm("Alfa"), norm("BEI-LLW"), norm("all road")): 114,

        (norm("LakeOil"), norm("DAR"), norm("Mzuzu")): 127,
        (norm("Camel"), norm("DAR - LLW"), norm("Direct")): 128,
        (norm("TOTSA"), norm("BEI-BT"), norm("normal")): 129,
    }

    db_routes = fetch_db_gasoil_routes()

    # Resolve route_id for each CSV column
    col_route_id = {}
    unresolved_cols = []
    for col, meta in sorted(col_meta.items()):
        k = meta["k"]
        if k in overrides:
            col_route_id[col] = overrides[k]
        elif k in db_routes:
            col_route_id[col] = db_routes[k]
        else:
            unresolved_cols.append((col, meta))

    print("\n==============================")
    print("RUN 2 GASOIL NEGOTIATED CSV SEED")
    print("==============================")
    print(f"CSV columns with route headers found: {len(col_meta)}")
    print(f"Resolved columns: {len(col_route_id)}")
    print(f"Unresolved columns: {len(unresolved_cols)}")
    if unresolved_cols:
        print("\nUNRESOLVED COLUMNS (will NOT be inserted):")
        for col, meta in unresolved_cols:
            print(f"  - col #{col}: supplier={meta['supplier']!r}, route={meta['route_name']!r}, mode={meta['transport_mode']!r}")
        print("\nFix unresolved columns first (route/supplier names) before proceeding.")
        raise SystemExit(2)

    # Build upsert rows from keys in column A (first cell) for all data rows
    # We consider any row where col0 is a non-empty key name.
    upserts = []  # list of (route_id, key, value_decimal)
    for r in rows:
        if not r:
            continue
        key_name = (r[0] or "").strip()
        if key_name == "":
            continue

        # Skip the "SUPPLIER" banner row if it ever appears as a key
        if key_name.strip().upper() == "SUPPLIER":
            continue

        # For each data column, take numeric values only
        for col, route_id in col_route_id.items():
            if col >= len(r):
                continue
            dec = parse_decimal(r[col])
            if dec is None:
                continue
            upserts.append((route_id, key_name, dec))

    print(f"\nNegotiated key/value cells to upsert (numeric only): {len(upserts)}")

    if not upserts:
        print("⚠️ Nothing to insert (no numeric cells parsed).")
        return

    # Chunk inserts to avoid overly large SQL statements
    CHUNK = 300
    total_done = 0
    now_expr = "NOW()"

    for i in range(0, len(upserts), CHUNK):
        chunk = upserts[i:i+CHUNK]
        values_sql_parts = []
        for route_id, key_name, dec in chunk:
            # key is varchar(64) - keep as-is but escape single quotes
            k = key_name.replace("'", "''")
            values_sql_parts.append(
                f"('{k}', {dec}, '{NOTES}', {now_expr}, {now_expr}, {NEGOTIATION_SET_ID}, {route_id})"
            )

        join_values = ",\n        ".join(values_sql_parts)

        sql = f"""
        INSERT INTO er_pricing_routenegotiatedvalue
        (key, value, notes, created_at, updated_at, negotiation_set_id, route_id)
        VALUES
        {join_values}
        ON CONFLICT (negotiation_set_id, route_id, key)
        DO UPDATE SET
          value = EXCLUDED.value,
          notes = EXCLUDED.notes,
          updated_at = EXCLUDED.updated_at;
        """
        run_psql_stdin(sql)
        total_done += len(chunk)
        print(f"  - Upserted {total_done}/{len(upserts)}")

    print("\n✅ Done: Negotiated values seeded (UPSERT).")
    print("Next step after this: ensure Run 2 (run_id=2) has RoutePricingInput rows for new routes 127/128/129.")


if __name__ == "__main__":
    main()
