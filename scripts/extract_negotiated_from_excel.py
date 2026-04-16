#!/usr/bin/env python3
import re
import math
import pandas as pd

XLSX = "/opt/workflow/data/er_pricing/run2_negotiated_routes.xlsx"
OUT  = "/opt/workflow/data/er_pricing/run2_negotiated_routes_extracted.csv"

def norm(s: str) -> str:
    s = "" if s is None else str(s)
    s = s.strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = s.replace("–", "-").replace("—", "-")
    return s

# --- PATCH: route header normalization/joining to avoid split keys like "Dar-" + "Mzuzu" ---
def _compact(s):
    if s is None:
        return ""
    s = str(s).strip()
    return " ".join(s.split())

def _is_generic_route_sub(s):
    s = _compact(s).upper().replace(" ", "").replace("-", "").replace("_", "")
    return s in {"", "NONE", "N/A", "ALLROAD", "ALLRAIL", "ROAD", "RAIL", "DIRECT", "NORMAL", "NOCMA"}

def _join_route_parts(route_main, route_sub):
    """
    Excel headers sometimes split a route name across two header rows.
    Examples we must join:
      "Dar-" + "Mzuzu"      -> "Dar-Mzuzu"
      "DAR"  + "LLW"        -> "DAR-LLW"
      "BEI-BT" + "NORMAL_NOCMA" -> keep base route "BEI-BT" (sub info should NOT become part of route identity)
    """
    rm = _compact(route_main)
    rs = _compact(route_sub)

    if not rm and not rs:
        return ""

    # If sub is empty or generic label, keep main only
    if _is_generic_route_sub(rs):
        return rm

    # Join split route names:
    # Case 1: main ends with "-" (e.g. "Dar-") -> append sub directly
    if rm.endswith("-"):
        return rm + rs

    # Case 2: main looks like a hub token and sub looks like destination token -> join with "-"
    # e.g. "DAR" + "LLW" => "DAR-LLW"
    if rm.upper() in {"DAR", "BEI", "NAC", "TANGA"} and rs:
        return rm + "-" + rs

    # Otherwise default: keep main only (do NOT inflate route identity with subport-like strings)
    return rm
# --- END PATCH ---

def is_nan(x) -> bool:
    try:
        return x is None or (isinstance(x, float) and math.isnan(x))
    except Exception:
        return x is None

# Map Excel row labels -> RouteNegotiatedValue.key (TERM_KEYS)
LABEL_TO_KEY = {
    norm("Ex-Tank Margin"): "ex_tank_margin_usd_mt",
    norm("Storage loss (%)"): "storage_loss_pct",
    norm("Handling (US$/M3)"): "handling_usd_m3",
    norm("RAIL US$ Tonne"): "rail_usd_tonne",
    norm("Railage (Chil-Chpk) (tpl)"): "railage_chil_chpk_tpl",
    norm("Railage (BT-LL) (MK/tonne)"): "railage_bt_ll_mk_tonne",
    norm("Road (forex)US$/M3"): "road_forex_usd_m3",
    norm("Road (forex) US$/M3"): "road_forex_usd_m3",
    norm("Road (tpl)"): "road_tpl",
    norm("Clearing / handling Charge(tpl)"): "clearing_handling_tpl",
    norm("Clearing / handling Charge (tpl)"): "clearing_handling_tpl",
    norm("Rail loss (%)"): "rail_loss_pct",
    norm("ROAD loss (%)"): "road_loss_pct",
    norm("Road loss (%)"): "road_loss_pct",
    norm("DUTY"): "duty_tpl",
    norm("DUTY (tpl)"): "duty_tpl",
    norm("EXCISE DUTY"): "excise_duty_tpl",
    norm("EXCISE DUTY (tpl)"): "excise_duty_tpl",
    norm("ROUTE SHARE"): "route_share_pct",
    norm("ROUTE SHARE (%)"): "route_share_pct",
    norm("DEEMED IBLC LILONGWE"): "deemed_iblc_tpl",
    norm("DEEMED IBLC LILONGWE tpl"): "deemed_iblc_tpl",
    norm("DEEMED IBLC LILONGWE (tpl)"): "deemed_iblc_tpl",
}

# Read sheet
df = pd.read_excel(XLSX, sheet_name=0, header=None)

# Header rows (0-based)
SUPPLIER_ROW_A = 2   # row with supplier names (e.g. Camel, LakeOil)
ROUTE_ROW      = 8   # row with route name (e.g. DAR-Lilongwe)
SUPPLIER_ROW_B = 9   # sometimes supplier appears here if row2 blank

# Find row indices for negotiated labels (col 0)
row_index_by_key = {}
for r in range(df.shape[0]):
    lbl = df.iat[r, 0]
    if is_nan(lbl):
        continue
    k = LABEL_TO_KEY.get(norm(lbl))
    if k:
        row_index_by_key[k] = r

print("Workbook:", XLSX)
print("Shape:", df.shape)
print("Negotiated rows found:", len(row_index_by_key))
missing = [k for k in sorted(set(LABEL_TO_KEY.values())) if k not in row_index_by_key]
if missing:
    print("WARNING missing negotiated rows in sheet:", missing)

records = []
unheaded_cols = 0

# Iterate columns 1..end (col0 is labels)
for c in range(1, df.shape[1]):
    sup = df.iat[SUPPLIER_ROW_A, c] if SUPPLIER_ROW_A < df.shape[0] else None
    sup2 = df.iat[SUPPLIER_ROW_B, c] if SUPPLIER_ROW_B < df.shape[0] else None
    route = df.iat[ROUTE_ROW, c] if ROUTE_ROW < df.shape[0] else None

    supplier = None
    if not is_nan(sup):
        supplier = str(sup).strip()
    elif not is_nan(sup2):
        supplier = str(sup2).strip()

    route_main = None if is_nan(route) else str(route).strip()
    route_sub  = None if is_nan(sup2) else str(sup2).strip()  # keep for matching if needed
    route_main = _join_route_parts(route_main, route_sub)
	
    # require at least route_main + supplier to be meaningful
    if not supplier or not route_main:
        unheaded_cols += 1
        continue

    for key, r in row_index_by_key.items():
        val = df.iat[r, c]
        if is_nan(val):
            continue

        # keep raw numeric/string as-is; loader will Decimal() it
        records.append({
            "fuel_code": "PETROL",       # this file is petrol structure (Density 0.74, Platt's FOB Med)
            "supplier": supplier,
            "route_main": route_main,
            "route_sub": route_sub,      # optional helper for matching
            "key": key,
            "value": str(val).replace(",", "").strip(),
        })

out_df = pd.DataFrame(records)
out_df.to_csv(OUT, index=False)

print("Extracted rows:", len(out_df))
print("Skipped columns (missing supplier/route header):", unheaded_cols)
print("CSV written:", OUT)
print("Preview:")
print(out_df.head(20).to_string(index=False))
