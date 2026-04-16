import re
from pathlib import Path

import fitz


PAYSLIPS_DIR = Path("/app/data/payroll_reports")


class PayslipImportError(Exception):
    pass


def _candidate_payslip_files(employee_code: str):
    code = str(employee_code).strip().zfill(3)
    return sorted(
        PAYSLIPS_DIR.glob(f"001_{code}_*.pdf"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )


def latest_payslip_file(employee_code: str):
    files = _candidate_payslip_files(employee_code)
    if not files:
        raise PayslipImportError(f"No payslip PDF found for employee code {employee_code}")
    return files[0]

def _extract_amount(label: str, text: str):
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    for i, line in enumerate(lines):
        if line.lower() == label.lower():
            for j in range(i + 1, min(i + 4, len(lines))):
                candidate = lines[j].replace(",", "")
                if re.fullmatch(r"[0-9]+\.[0-9]{2}", candidate):
                    return candidate

    return None

def read_latest_payslip(employee_code: str, password: str):
    pdf_path = latest_payslip_file(employee_code)

    doc = fitz.open(str(pdf_path))
    ok = doc.authenticate(password)
    if not ok:
        raise PayslipImportError("Failed to authenticate payslip PDF")

    text = ""
    for page in doc:
        text += page.get_text()

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    gross_salary = _extract_amount("Total Earnings", text)
    basic_salary = _extract_amount("Basic Salary", text)
    staff_loans = _extract_amount("Staff Loans", text)

    total_deductions = None
    net_salary = None
    employment_type = None

    for i, line in enumerate(lines):
        if line == "Total Earnings" and i + 2 < len(lines):
            a = lines[i + 1].replace(",", "")
            b = lines[i + 2].replace(",", "")
            if re.fullmatch(r"[0-9]+\.[0-9]{2}", a) and re.fullmatch(r"[0-9]+\.[0-9]{2}", b):
                total_deductions = b

        if line == "NETT PAY" and i - 1 >= 0:
            prev_val = lines[i - 1].replace(",", "")
            if re.fullmatch(r"[0-9]+\.[0-9]{2}", prev_val):
                net_salary = prev_val

        if line in {"Permanent", "Contract", "Temporary", "Casual"}:
            employment_type = line

    return {
        "file": str(pdf_path),
        "employee_code": str(employee_code).zfill(3),
        "gross_salary": gross_salary,
        "net_salary": net_salary,
        "total_deductions": total_deductions,
        "staff_loans": staff_loans,
        "basic_salary": basic_salary,
        "employment_type": employment_type,
        "raw_text": text,
    }
