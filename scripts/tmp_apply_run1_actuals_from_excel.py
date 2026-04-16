from decimal import Decimal, InvalidOperation
import re

import openpyxl
from django.db import transaction
from er_pricing.models import PricingRun, FuelProduct, Route, RoutePricingResult

RUN_ID = 1
XLSX_PATH = "/data/er_pricing/Data to use.xlsx"

# Excel row label -> RoutePricingResult field
LABEL_TO_FIELD = {
    "FOB": "fob_tpl",
    "RAILAGE": "rail_tpl",
    "ROAD FREIGHT": "road_tpl",
    "CLEARING AND HANDLING CHARGES": "clearing_handling_tpl",
    "BROKERS COMMISSION": "broker_commission_tpl",
    "GIT INSURANCE": "git_ins_tpl",
    "LOSSES": "storage_loss_tpl",       # Excel has one LOSSES line; DB has split loss fields; we store it here
    "IBLC (BT/LL)": "iblc_llw_tpl",
}

# Excel fuel name -> DB FuelProduct.code
FUEL_MAP = {
    "PETROL": "PETROL",
    "DIESEL": "GASOIL",
    "PARAFFIN": "KEROSENE",
}

# We only load the BT/LL (weighted) row into the single route used by run_detail (AA)
TARGET_ROUTE_COL = "AA"

def norm(s):
    return re.sub(r"[^A-Z0-9/()]+", " ", (str(s or "").strip().upper())).strip()

def to_decimal(v):
    if v is None:
        return Decimal("0")
    if isinstance(v, (int, float)):
        return Decimal(str(v))
    s = str(v).strip()
    if s in ("", "-", "—"):
        return Decimal("0")
    s = s.replace(",", "").replace(" ", "")
    try:
        return Decimal(s)
    except InvalidOperation:
        raise ValueError(f"Cannot parse number: {v!r}")

def find_header_and_actual_cols(ws):
    """
    Find the row that contains PETROL / DIESEL / PARAFFIN and then pick ACTUAL columns.
    We assume header layout: PETROL (two cols: DEEMED, ACTUAL), same for DIESEL, PARAFFIN.
    """
    for r in range(1, ws.max_row + 1):
        vals = [norm(ws.cell(r, c).value) for c in range(1, ws.max_column + 1)]
        if "PETROL" in vals and "DIESEL" in vals and "PARAFFIN" in vals:
            fuel_positions = {v: vals.index(v) + 1 for v in ("PETROL", "DIESEL", "PARAFFIN")}
            # ACTUAL is the second column after the fuel header -> +2 (DEEMED) then ACTUAL
            # But in your file detection earlier it was: PETROL actual col=3, DIESEL=5, PARAFFIN=7
            actual_cols = {
                "PETROL": fuel_positions["PETROL"] + 2,
                "DIESEL": fuel_positions["DIESEL"] + 2,
                "PARAFFIN": fuel_positions["PARAFFIN"] + 2,
            }
            return r, actual_cols
    raise RuntimeError("Could not find header row containing PETROL/DIESEL/PARAFFIN")

def find_label_rows(ws, wanted_labels):
    found = {}
    for r in range(1, ws.max_row + 1):
        label = norm(ws.cell(r, 1).value)
        if label in wanted_labels:
            found[label] = r
    missing = [x for x in wanted_labels if x not in found]
    if missing:
        raise RuntimeError(f"Missing required labels in column A: {missing}")
    return found

# --- main ---
run = PricingRun.objects.get(id=RUN_ID)
target_route = None  # resolved per fuel (Route rows are per fuel)

wb = openpyxl.load_workbook(XLSX_PATH, data_only=True)
ws = wb.active

header_row, actual_cols = find_header_and_actual_cols(ws)
label_rows = find_label_rows(ws, set(LABEL_TO_FIELD.keys()))

# OVERRIDE: confirmed ACTUAL columns from scan
actual_cols = {'PETROL': 3, 'DIESEL': 5, 'PARAFFIN': 7}


print("APPLY ACTUALS FROM EXCEL -> RoutePricingResult")
print("RUN:", run.id, run.run_date, run.status)
print("XLSX:", XLSX_PATH)
print("TARGET_ROUTE_COL:", TARGET_ROUTE_COL)
print("Detected ACTUAL columns:", actual_cols)
print("Detected label rows:", label_rows)
print()

updated = 0
created = 0

with transaction.atomic():
    for excel_fuel, db_code in FUEL_MAP.items():
        fuel = FuelProduct.objects.get(code=db_code)
        # Pick the correct DAR - LLW route per fuel
        target_col = {'PETROL':'AA','GASOIL':'AE','KEROSENE':'D'}[fuel.code]
        target_route = Route.objects.get(fuel=fuel, excel_column=target_col)

        rpr, was_created = RoutePricingResult.objects.get_or_create(
            run=run,
            fuel=fuel,
            route=target_route,
        )

        if was_created:
            created += 1

        col = actual_cols[excel_fuel]

        print("--------------------------------------------------------------------------------")
        print("FUEL:", excel_fuel, "| DB_CODE:", db_code, "| writing to RoutePricingResult id=", rpr.id)

        for label, field in LABEL_TO_FIELD.items():
            row = label_rows[label]
            val = ws.cell(row, col).value
            dec = to_decimal(val)

            # show old -> new
            old = getattr(rpr, field, None)
            print(f"{label:<28} -> {field:<26} : {old} -> {dec}")

            setattr(rpr, field, dec)

        rpr.save()
        updated += 1

print()
print("SUMMARY: updated_rows=", updated, "| created_rows=", created)
print("NOTE: 'Change' and 'Percentage Change' are computed by the system (FuelWeightedResult / build), not imported.")
