from pathlib import Path

PAYROLL_REPORTS_DIR = Path("/app/data/payroll_reports")

class PayrollImportError(Exception):
    pass


def latest_salary_file():
    files = sorted(
        PAYROLL_REPORTS_DIR.glob("SALARIES*.txt"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not files:
        raise PayrollImportError(
            f"No salary txt files found in {PAYROLL_REPORTS_DIR}"
        )
    return files[0]


def parse_salary_line(line: str):
    line = line.rstrip("\n")

    if not line.startswith("PAY"):
        return None
    if "Salary" not in line:
        return None

    employee_code = line[46:49].strip()
    name = line[61:91].strip()
    amount_raw = line[91:103].strip()
    pay_date_raw = line[103:111].strip()
    bank = line[111:114].strip()
    description = line[114:].strip()

    if not employee_code or not name or not amount_raw.isdigit():
        return None

    return {
        "employee_code": employee_code,
        "name": name,
        "amount": int(amount_raw) / 100,
        "pay_date": pay_date_raw,
        "bank": bank,
        "description": description,
        "raw": line,
    }


def load_latest_salary_records():
    salary_file = latest_salary_file()

    records = []
    with salary_file.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            parsed = parse_salary_line(line)
            if parsed:
                records.append(parsed)

    return {
        "file": str(salary_file),
        "records": records,
    }


def get_latest_salary_by_employee_code(employee_code: str):
    employee_code = str(employee_code).strip().zfill(3)

    payload = load_latest_salary_records()
    for record in payload["records"]:
        if record["employee_code"] == employee_code:
            return record

    return None
