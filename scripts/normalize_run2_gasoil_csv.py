import csv
import re

IN_PATH  = "/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"
OUT_PATH = "/tmp/er_pricing_uploads/run2_negotiated_routes_extracted.csv"

FUEL_CODE = "GASOIL"

IGNORE_ROUTE_SUB = {
    "", "NONE", "N/A",
    "ALLROAD", "ALL-ROAD", "ALL_ROAD",
    "ALLRAIL", "ALL-RAIL", "ALL_RAIL",
    "ROAD", "RAIL", "DIRECT",
    "NORMAL", "NOCMA", "NORMAL_NOCMA", "ALLROAD_NOCMA",
}

JOIN_TOKENS = {"LLW", "MZUZU", "BT", "CHIL", "CHPK"}

def compact(s):
    s = (s or "").strip()
    return re.sub(r"\s+", " ", s)

def norm_supplier(s):
    s = compact(s).upper()
    s = s.replace("LAKEOIL-NOCMA", "LAKEOIL")
    s = s.replace("AUGUSTA-NOCMA", "AUGUSTA")
    s = s.replace("AUGUSTA NOCMA", "AUGUSTA")
    s = s.replace("LAKEOIL NOCMA", "LAKEOIL")
    return s

def norm_route_main(rm):
    rm = compact(rm).upper()
    rm = rm.replace("BEIRA", "BEI")
    rm = rm.replace(" ", "")
    rm = rm.replace("_", "-")
    rm = re.sub(r"-{2,}", "-", rm)
    return rm

def norm_route_sub(rs):
    rs = compact(rs).upper()
    rs = rs.replace(" ", "")
    rs = rs.replace("-", "")
    rs = rs.replace("_", "")
    return rs

def should_join(rm, rs):
    if rs not in JOIN_TOKENS:
        return False
    if rm.endswith("-"):
        return True
    if rm in {"DAR", "DAR-"}:
        return True
    return False

rows = []
with open(IN_PATH, newline="") as f:
    r = csv.DictReader(f)
    fieldnames = r.fieldnames
    for row in r:
        fuel = compact(row.get("fuel_code", "")).upper()

        sup = norm_supplier(row.get("supplier", ""))
        rm  = norm_route_main(row.get("route_main", ""))
        rs_raw = row.get("route_sub", "")
        rs = norm_route_sub(rs_raw)

        if fuel == FUEL_CODE:
            if rs in {x.replace("-", "").replace("_", "").replace(" ", "") for x in IGNORE_ROUTE_SUB}:
                rs = ""

            if rs and should_join(rm, rs):
                rm = rm.rstrip("-") + "-" + rs
                rs = ""

        rm = rm.replace("--", "-").strip("-")

        row["supplier"] = sup
        row["route_main"] = rm
        row["route_sub"] = rs
        rows.append(row)

with open(OUT_PATH, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    for row in rows:
        w.writerow(row)

print("OK: normalized CSV overwritten at:", OUT_PATH)
