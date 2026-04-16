from datetime import date, datetime

from sage_integration.services import SageBudgetService


class LoanHRImportError(Exception):
    pass


def _parse_sage_date(value):
    if not value:
        return None

    value = str(value).strip()
    if not value:
        return None

    for fmt in ("%b %d %Y %I:%M%p", "%b %e %Y %I:%M%p", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue

    return None


def _calculate_age(birth_date):
    if not birth_date:
        return None

    today = date.today()
    years = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years


def get_hr_profile_by_name(first_name: str, last_name: str):
    svc = SageBudgetService()
    svc.database = "HRData"

    first_name = (first_name or "").replace("'", "''").strip()
    last_name = (last_name or "").replace("'", "''").strip()

    if not first_name or not last_name:
        return None

    sql = f"""
    SELECT TOP 1
        ec.Code,
        ec.FirstName,
        ec.LastName,
        ec.BirthDate,
        ec.DateJoinedCompany,
        ec.ContractType,
        pc.LongDescription
    FROM EmployeeCodes ec
    LEFT JOIN EmployeevsPositionLink evp
        ON evp.EmployeeID = ec.ID
    LEFT JOIN PositionCodes pc
        ON pc.ID = evp.PositionID
    WHERE ec.FirstName = '{first_name}'
      AND ec.LastName = '{last_name}'
    ORDER BY evp.PositionStartDate DESC, ec.ID
    """

    output = svc._run_sql(sql)

    lines = [line.rstrip() for line in output.splitlines() if line.strip()]
    data_lines = []

    header_seen = False
    for line in lines:
        if "Code\tFirstName\tLastName\tBirthDate\tDateJoinedCompany\tContractType\tLongDescription" in line:
            header_seen = True
            continue
        if not header_seen:
            continue
        if line.startswith("(") or line.startswith("Setting "):
            break
        if "\t" in line:
            data_lines.append(line)

    if not data_lines:
        return None

    parts = data_lines[0].split("\t")
    while len(parts) < 7:
        parts.append("")

    employee_code, first_name, last_name, birth_date_raw, joined_raw, contract_type, position = parts[:7]

    birth_date = _parse_sage_date(birth_date_raw)
    joined_date = _parse_sage_date(joined_raw)

    return {
        "employee_code": str(employee_code).zfill(3),
        "first_name": first_name.strip(),
        "last_name": last_name.strip(),
        "birth_date": birth_date,
        "first_appointment_date": joined_date,
        "terms_of_appointment": (
            "Permanent"
            if (contract_type or "").strip().upper() == "PERM"
            else "Fixed Term"
            if (contract_type or "").strip().upper() == "FT"
            else ""
        ),
        "position": (position or "").strip(),
        "age": _calculate_age(birth_date),
    }
