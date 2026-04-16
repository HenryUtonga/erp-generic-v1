#!/usr/bin/env python3
"""
Seed KEROSENE negotiated values from:
  /opt/workflow/data/er_pricing/run2_kerosene_negotiated_routes.csv
into:
  er_pricing_routenegotiatedvalue
for NegotiationSet id=1 (active 2023-01-01)

DB unique constraint:
  (negotiation_set_id, route_id, key)
So we UPSERT safely.

KEROSENE routes already exist:
  119 IPG      Dar - Mzuzu  Direct
  120 IPG      DAR - LLW    Direct
  121 IPG      NAC-BT       all rail
  122 Glencore BEI-BT       all road
  123 Glencore BEI-LLW      all road

CSV structure (confirmed):
- Row 3  (supplier names)
- Row 9  (route_name)
- Row 10 (transport/mode)
- Column A = key names, numeric cells = values
"""

import csv
import re
import subprocess
from decimal import Decimal, InvalidOperation

CSV_PATH = "/opt/workflow/data/er_pricing/run2_kerosene_negotiated_routes.csv"

DB_USER = "workflowuser"
DB_NAME = "workflowdb"
NEGOTIATION_SET_ID = 1

NOTES = "run2_kerosene_csv_seed"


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


def fetch_db_kerosene_routes():
    sql = """
    SELECT
        r.id,
        s.name AS supplier_name,
        r.route_name,
        COALESCE(r.transport_mode,'') AS transport_mode
    FROM er_pricing_route r
    JOIN er_pricing_supplier s ON s.id = r.supplier_id
    JOIN er_pricing_fuelproduct f ON f.id = r.fuel_id
    WHERE f.code = 'KEROSENE';
    """.strip()

    out = run_psql_capture(sql)
    routes = {}
    for line in out.splitlines():
        rid, supplier, rname, mode = line.split("\t")
        routes[(norm(supplier), norm(rname), norm(mode))] = int(rid)
    return routes


def parse_decimal(val: str):
    if val is None:
        return None
    s = str(val).strip()
    if s == "" or s == ".":
        return None
    s = s.replace(",", "")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def main():
    with open(CSV_PATH, newline="") as f:
        rows = list(csv.reader(f))

    if len(rows) < 10:
        raise SystemExit(f"CSV too short: {len(rows)} rows (expected >= 10).")

    supplier_row = rows[2]  # row 3 in nl
    route_row = rows[8]     # row 9 in nl
    mode_row = rows[9]      # row 10 in nl

    max_cols = max(len(supplier_row), len(route_row), len(mode_row))

    col_meta = {}
    for col in range(1, max_cols):
        supplier = supplier_row[col].strip() if col < len(supplier_row) else ""
        rname = route_row[col].strip() if col < len(route_row) else ""
        mode = mode_row[col].strip() if col < len(mode_row) else ""
        if not (supplier or rname or mode):
            continue
        col_meta[col] = (supplier, rname, mode, (norm(supplier), norm(rname), norm(mode)))

    db_routes = fetch_db_kerosene_routes()

    col_route_id = {}
    unresolved = []
    for col, (supplier, rname, mode, k) in sorted(col_meta.items()):
        rid = db_routes.get(k)
        if not rid:
            unresolved.append((col, supplier, rname, mode))
        else:
            col_route_id[col] = rid

    print("\n==============================")
    print("RUN 2 KEROSENE NEGOTIATED CSV SEED")
    print("==============================")
    print(f"CSV route columns found: {len(col_meta)}")
    print(f"Resolved columns: {len(col_route_id)}")
    print(f"Unresolved columns: {len(unresolved)}")

    if unresolved:
        print("\nUNRESOLVED (will not insert):")
        for col, supplier, rname, mode in unresolved:
            print(f"  - col #{col}: supplier={supplier!r}, route={rname!r}, mode={mode!r}")
        raise SystemExit(2)

    upserts_map = {}
    for r in rows:
        if not r:
            continue
        key_name = (r[0] or "").strip()
        if key_name == "":
            continue
        if key_name.strip().upper() == "SUPPLIER":
            continue

        for col, route_id in col_route_id.items():
            if col >= len(r):
                continue
            dec = parse_decimal(r[col])
            if dec is None:
                continue
            upserts_map[(route_id, key_name)] = dec

    upserts = [(rid, k, v) for (rid, k), v in upserts_map.items()]
    print(f"\nNegotiated key/value cells to upsert (numeric only): {len(upserts)}")
    if not upserts:
        print("⚠️ Nothing to insert.")
        return

    CHUNK = 300
    total_done = 0
    now_expr = "NOW()"

    for i in range(0, len(upserts), CHUNK):
        chunk = upserts[i:i+CHUNK]
        values_sql_parts = []
        for route_id, key_name, dec in chunk:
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

    print("\n✅ Done: KEROSENE negotiated values seeded (UPSERT).")


if __name__ == "__main__":
    main()
