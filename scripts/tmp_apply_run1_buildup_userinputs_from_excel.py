from decimal import Decimal, InvalidOperation
import re
import openpyxl
from django.db import transaction
from er_pricing.models import PricingRun, FuelProduct, BuildUpUserInput

RUN_ID = 1
XLSX_PATH = "/data/er_pricing/Data to use.xlsx"

# Excel label -> BuildUpUserInput field
LABEL_TO_FIELD = {
    "ENERGY REGULATORY LEVY": "ac19",
    "ROAD LEVY": "ac20",
    "MBS CESS": "ac21",
    "RURAL ELECTRIFICATION LEVY": "ac22",
    "SFR LEVY": "ac23",
    "DISTRIBUTION FUND": "ac24",
    "CARBON LEVY": "ac25",
    "IBLC RECOVERY": "ac26",          # <-- user input (fixed in engine)
    "FINANCING CHARGES": "ac27",      # <-- stored in DB as UNDER_RECOVERY field name, but it is ac27
    "IMPORT MARGIN": "ac36",
    "RETAIL MARGIN": "ac42",
}

# Excel header fuel -> DB fuel code
FUEL_MAP = {
    "PETROL": "PETROL",
    "DIESEL": "GASOIL",
    "PARAFFIN": "KEROSENE",
}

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
    # We know from your scan:
    # row 4 has PETROL/DIESEL/PARAFFIN
    # row 5 has DEEMED/ACTUAL under each
    # ACTUAL cols are: PETROL=3, DIESEL=5, PARAFFIN=7
    return 4, {"PETROL": 3, "DIESEL": 5, "PARAFFIN": 7}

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

run = PricingRun.objects.get(id=RUN_ID)

wb = openpyxl.load_workbook(XLSX_PATH, data_only=True)
ws = wb.active

_, actual_cols = find_header_and_actual_cols(ws)
label_rows = find_label_rows(ws, set(LABEL_TO_FIELD.keys()))

print("APPLY BUILD-UP USER INPUTS (ACTUAL) FROM EXCEL -> BuildUpUserInput")
print("RUN:", run.id, run.run_date, run.status)
print("XLSX:", XLSX_PATH)
print("ACTUAL_COLS:", actual_cols)
print("LABEL_ROWS:", label_rows)
print()

updated = 0

with transaction.atomic():
    for excel_fuel, db_code in FUEL_MAP.items():
        fuel = FuelProduct.objects.get(code=db_code)
        ui, _ = BuildUpUserInput.objects.get_or_create(run=run, fuel=fuel)

        col = actual_cols[excel_fuel]
        print("--------------------------------------------------------------------------------")
        print("FUEL:", excel_fuel, "| DB_CODE:", db_code, "| BuildUpUserInput id=", ui.id)

        for label, field in LABEL_TO_FIELD.items():
            row = label_rows[label]
            val = ws.cell(row, col).value
            dec = to_decimal(val)

            old = getattr(ui, field)
            print(f"{label:<30} -> {field:<5} : {old} -> {dec}")
            setattr(ui, field, dec)

        ui.save()
        updated += 1

print()
print("SUMMARY: fuels_updated =", updated)
print("NOTE: 'PRICE STABILIZATION FUND' is NOT in BuildUpUserInput fields; it is handled in PriceBuildUpResult logic.")
