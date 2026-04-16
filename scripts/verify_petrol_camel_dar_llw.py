import csv
from decimal import Decimal

from er_pricing.models import RoutePricingInput
from er_pricing.engine_petrol import (
    petrol_AA16_fob_tpl,
    petrol_AA18_storage_loss_tpl,
    petrol_AA20_handling_tpl,
    petrol_AA22_rail_tpl,
    petrol_AA27_rail_loss_tpl,
    petrol_AA29_storage_loss_tpl,
    petrol_AA31_handling2_tpl,
    petrol_AA33_road_tpl,
    petrol_AA38_broker_commission_tpl,
    petrol_AA39_git_ins_tpl,
    petrol_AA43_road_loss_tpl_partial,
    petrol_AA44_iblc_llw_tpl_partial,
    petrol_AA46_deemed_iblc_llw_tpl,
    petrol_AA47_psf_revenue_tpl,
)

# IMPORTANT: this is the CONTAINER path (not /opt/workflow/...)
CSV_PATH = "/data/er_pricing/Copy of PDP PRICING - APM February 2023 -iii- Petro.csv"

RUN_ID = 2
FUEL_CODE = "PETROL"
SUPPLIER_NAME = "Camel"
ROUTE_NAME = "DAR-Lilongwe"


def d(x) -> Decimal:
    """Parse CSV numeric strings safely into Decimal. '-' / blank => 0."""
    if x is None:
        return Decimal("0")
    s = str(x).strip()
    if s == "" or s == "-" or s == "-   ":
        return Decimal("0")
    s = s.replace('"', "").replace(",", "").strip()
    try:
        return Decimal(s)
    except Exception:
        return Decimal("0")


def load_rows():
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def find_column_index(rows):
    """
    Find the column where:
      supplier row has "Camel"
      AND the route row (the one with route names) has "DAR-Lilongwe" at same col.

    This avoids mixing 2007 vs 2022 blocks.
    """
    supplier_row_idx = None
    route_row_idx = None

    # 1) locate a row that contains supplier names (it will include Camel)
    for i, r in enumerate(rows):
        if any(cell.strip() == SUPPLIER_NAME for cell in r):
            supplier_row_idx = i
            break
    if supplier_row_idx is None:
        raise RuntimeError(f"Could not find supplier row containing '{SUPPLIER_NAME}'")

    # 2) locate the route-name row (it contains DAR-Lilongwe and other routes)
    for i, r in enumerate(rows):
        if any(cell.strip() == ROUTE_NAME for cell in r):
            route_row_idx = i
            break
    if route_row_idx is None:
        raise RuntimeError(f"Could not find route row containing '{ROUTE_NAME}'")

    supplier_row = rows[supplier_row_idx]
    route_row = rows[route_row_idx]

    # find all cols where supplier matches Camel
    camel_cols = [j for j, cell in enumerate(supplier_row) if cell.strip() == SUPPLIER_NAME]
    if not camel_cols:
        raise RuntimeError("Supplier row found, but no Camel columns detected (unexpected).")

    # pick the camel col that also has DAR-Lilongwe on the route row
    for j in camel_cols:
        if j < len(route_row) and route_row[j].strip() == ROUTE_NAME:
            return j

    # fallback: sometimes the route row might be split; show debug hints
    raise RuntimeError(
        "Found Camel in supplier row, but could not match it to route 'DAR-Lilongwe' in any of those columns."
    )


def csv_value(rows, label, col):
    """Find first row whose first cell matches label exactly, then return value at col."""
    for r in rows:
        if not r:
            continue
        if r[0].strip() == label:
            return d(r[col]) if col < len(r) else Decimal("0")
    return None  # explicit: not found


def extract_engine_values():
    inp = (
        RoutePricingInput.objects
        .select_related("route", "route__supplier")
        .get(
            run_id=RUN_ID,
            fuel__code=FUEL_CODE,
            route__supplier__name__iexact=SUPPLIER_NAME,
            route__route_name__iexact=ROUTE_NAME,
        )
    )

    return {
        "AA16": petrol_AA16_fob_tpl(inp),
        "AA18": petrol_AA18_storage_loss_tpl(inp),
        "AA20": petrol_AA20_handling_tpl(inp),
        "AA22": petrol_AA22_rail_tpl(inp),
        "AA27": petrol_AA27_rail_loss_tpl(inp),
        "AA29": petrol_AA29_storage_loss_tpl(inp),
        "AA31": petrol_AA31_handling2_tpl(inp),
        "AA33": petrol_AA33_road_tpl(inp),
        "AA38": petrol_AA38_broker_commission_tpl(inp),
        "AA39": petrol_AA39_git_ins_tpl(inp),
        "AA43": petrol_AA43_road_loss_tpl_partial(inp),
        "AA44": petrol_AA44_iblc_llw_tpl_partial(inp),
        "AA46": petrol_AA46_deemed_iblc_llw_tpl(inp),
        "AA47": petrol_AA47_psf_revenue_tpl(inp),
    }


def main():
    rows = load_rows()
    col = find_column_index(rows)

    # Map engine keys -> CSV row labels
    want = [
        ("AA16", "FOB (tpl)"),
        ("AA18", "Storage loss (tpl)"),
        ("AA20", "Handling (tpl)"),
        ("AA22", "RAIL (tpl)"),
        ("AA27", "Rail loss (tpl)"),
        ("AA29", "Storage loss (tpl)"),   # NOTE: CSV has only one visible 'Storage loss (tpl)' line; AA29 may be that same line depending on sheet layout
        ("AA31", "Handling (tpl)"),       # NOTE: CSV has multiple 'Handling (tpl)' lines; if needed we’ll disambiguate after seeing output
        ("AA33", "Road (tpl)"),
        ("AA38", "BROKER COMMISSION(tpl)"),
        ("AA39", "GIT Ins(tpl)"),
        ("AA43", "ROAD loss (%) *"),      # This row is % not tpl; we may need the actual 'Loss' tpl row later. We'll refine based on your sheet.
        ("AA44", "IBLC"),                 # Many sheets label this differently; we may adjust after first run
        ("AA46", "DEEMED"),
        ("AA47", "PSF"),
    ]

    eng = extract_engine_values()

    print(f"\n--- ENGINE vs CSV ({SUPPLIER_NAME} • {ROUTE_NAME}) ---")
    print(f"CSV column index matched = {col}\n")

    # For now, compare the core ones we KNOW exist clearly in your CSV
    compare = [
        ("AA16", "FOB (tpl)"),
        ("AA22", "RAIL (tpl)"),
        ("AA27", "Rail loss (tpl)"),
        ("AA39", "GIT Ins(tpl)"),
        ("AA46", "DEEMED"),   # might not match label; we’ll adjust if None
        ("AA47", "PSF"),      # might not match label; we’ll adjust if None
    ]

    for key, label in compare:
        csvv = csv_value(rows, label, col)
        if csvv is None:
            print(f"{key}: CSV row label not found: '{label}'")
            continue
        diff = eng[key] - csvv
        print(f"{key}: engine={eng[key]} | csv={csvv} | diff={diff}")

    print("\n--- EXTRA (engine internal components) ---")
    for k in ["AA18", "AA20", "AA29", "AA31", "AA33", "AA38", "AA43", "AA44"]:
        print(f"{k}: {eng[k]}")


main()
