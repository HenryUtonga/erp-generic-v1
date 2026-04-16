from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ObjectDoesNotExist

from .models import SageExpenseMap

@dataclass
class SageBudgetRow:
    account_link: int
    budget_code: str
    budget_name: str
    period_date: str
    budget_amount: Decimal
    committed_amount: Decimal
    available_amount: Decimal


class SageIntegrationError(Exception):
    pass


class SageBudgetService:
    """
    Read-only Sage budget service using FreeTDS tsql from the Django container.

    This first version intentionally reads only the current effective budget
    from Sage's _etblBudgets table.

    Available balance for v1:
        available_amount = fBudget - fUnprocessedPOValue

    Notes:
    - If fUnprocessedPOValue is NULL, treat it as 0.
    - Connection details are read from environment variables.
    - This service is read-only.
    """

    def __init__(self) -> None:
        self.host = os.getenv("SAGE_SQL_HOST", "").strip()
        self.port = os.getenv("SAGE_SQL_PORT", "").strip()
        self.username = os.getenv("SAGE_SQL_USER", "").strip()
        self.password = os.getenv("SAGE_SQL_PASSWORD", "").strip()
        self.database = os.getenv("SAGE_SQL_DATABASE", "").strip()

    def _validate_config(self) -> None:
        missing = []
        for key, value in {
            "SAGE_SQL_HOST": self.host,
            "SAGE_SQL_PORT": self.port,
            "SAGE_SQL_USER": self.username,
            "SAGE_SQL_PASSWORD": self.password,
            "SAGE_SQL_DATABASE": self.database,
        }.items():
            if not value:
                missing.append(key)

        if missing:
            raise SageIntegrationError(
                "Missing Sage SQL configuration: " + ", ".join(missing)
            )

    @staticmethod
    def _to_decimal(value: Any) -> Decimal:
        if value in (None, "", "NULL"):
            return Decimal("0")
        try:
            return Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise SageIntegrationError(f"Could not convert value to Decimal: {value}") from exc

    def _run_sql(self, sql: str) -> str:
        self._validate_config()

        command = [
            "tsql",
            "-H",
            self.host,
            "-p",
            self.port,
            "-U",
            self.username,
            "-P",
            self.password,
            "-D",
            self.database,
        ]

        try:
            result = subprocess.run(
                command,
                input=sql,
                text=True,
                capture_output=True,
                check=False,
                timeout=30,
            )
        except subprocess.TimeoutExpired as exc:
            raise SageIntegrationError("Timed out while connecting to Sage SQL Server.") from exc
        except Exception as exc:
            raise SageIntegrationError(f"Failed to run tsql: {exc}") from exc

        output = (result.stdout or "") + ("\n" + result.stderr if result.stderr else "")

        if result.returncode != 0:
            raise SageIntegrationError(
                f"Sage SQL query failed with exit code {result.returncode}: {output}"
            )

        if "Msg " in output:
            raise SageIntegrationError(f"Sage SQL error: {output}")

        return output

    @staticmethod
    def _clean_lines(output: str) -> list[str]:
        cleaned: list[str] = []

        for raw_line in output.splitlines():
            line = raw_line.strip()

            if not line:
                continue

            # tsql environment noise
            if line.startswith("locale is"):
                continue
            if line.startswith("locale charset is"):
                continue
            if line.startswith("using default charset"):
                continue

            # row counters
            if line.startswith("(") and "row" in line.lower():
                continue

            # tsql prompts
            if line.endswith(">"):
                continue
            if line.startswith("1>") or line.startswith("2>") or line.startswith("3>"):
                continue

            # SQL Server login message
            if line.startswith("Setting ") and "default database in login packet" in line:
                continue

            cleaned.append(line)

        return cleaned

    def get_budget_by_account_link(
        self,
        account_link: int,
        period_id: int,
    ) -> SageBudgetRow | None:
        sql = f"""
SELECT
    a.AccountLink,
    a.Account,
    a.Description,
    CONVERT(VARCHAR(10), per.dPeriodDate, 120) AS PeriodDate,
    CAST(ISNULL(b.fBudget, 0) AS DECIMAL(18,2)) AS BudgetAmount,
    CAST(ISNULL(b.fUnprocessedPOValue, 0) AS DECIMAL(18,2)) AS CommittedAmount,
    CAST(ISNULL(b.fBudget, 0) - ISNULL(b.fUnprocessedPOValue, 0) AS DECIMAL(18,2)) AS AvailableAmount
FROM dbo._etblBudgets b
LEFT JOIN dbo.Accounts a
    ON b.iBudgetAccountID = a.AccountLink
LEFT JOIN dbo._etblPeriod per
    ON b.iBudgetPeriodID = per.idPeriod
WHERE b.iBudgetAccountID = {int(account_link)}
  AND b.iBudgetPeriodID = {int(period_id)};
"""
        output = self._run_sql(sql)
        lines = self._clean_lines(output)
        if not lines:
            return None

        value_line = lines[0]
        parts = value_line.split()

        if len(parts) < 7:
            raise SageIntegrationError(
                f"Unexpected Sage SQL output format while parsing budget row: {lines}"
            )

        account_link_value = int(parts[0])
        budget_code = parts[1]

        period_date = parts[-4]
        budget_amount = self._to_decimal(parts[-3])
        committed_amount = self._to_decimal(parts[-2])
        available_amount = self._to_decimal(parts[-1])

        budget_name = " ".join(parts[2:-4]).strip()

        return SageBudgetRow(
            account_link=account_link_value,
            budget_code=budget_code,
            budget_name=budget_name,
            period_date=period_date,
            budget_amount=budget_amount,
            committed_amount=committed_amount,
            available_amount=available_amount,
        )

    def test_connection(self) -> dict[str, str]:
        output = self._run_sql("SELECT @@VERSION;\n")
        lines = self._clean_lines(output)
        version = " ".join(lines) if lines else "Connected"
        return {
            "status": "ok",
            "server_version": version,
            "database": self.database,
            "host": self.host,
            "port": self.port,
        }
    def get_mapping(
        self,
        department_code: str,
        expense_group: str,
        expense_item: str,
    ) -> SageExpenseMap | None:
        try:
            return SageExpenseMap.objects.get(
                department_code=(department_code or "").strip(),
                expense_group=(expense_group or "").strip(),
                expense_item=(expense_item or "").strip(),
                is_active=True,
            )
        except ObjectDoesNotExist:
            return None

    def check_budget(
        self,
        department_code: str,
        expense_group: str,
        expense_item: str,
        period_id: int,
        requested_amount: Decimal | int | float | str,
    ) -> dict[str, Any]:
        mapping = self.get_mapping(
            department_code=department_code,
            expense_group=expense_group,
            expense_item=expense_item,
        )

        if not mapping:
            return {
                "ok": False,
                "reason": "mapping_not_found",
                "message": "No active Sage expense mapping was found.",
                "department_code": department_code,
                "expense_group": expense_group,
                "expense_item": expense_item,
            }

        budget_row = self.get_budget_by_account_link(
            account_link=mapping.sage_account_link,
            period_id=period_id,
        )

        if not budget_row:
            return {
                "ok": False,
                "reason": "budget_not_found",
                "message": "No Sage budget row was found for the mapped account and period.",
                "department_code": department_code,
                "expense_group": expense_group,
                "expense_item": expense_item,
                "sage_account_link": mapping.sage_account_link,
                "sage_budget_code": mapping.sage_budget_code,
                "sage_budget_name": mapping.sage_budget_name,
            }

        requested_decimal = self._to_decimal(requested_amount)
        enough_balance = requested_decimal <= budget_row.available_amount

        return {
            "ok": enough_balance,
            "reason": "sufficient_balance" if enough_balance else "insufficient_balance",
            "message": "Budget is sufficient." if enough_balance else "Insufficient budget balance.",
            "department_code": department_code,
            "expense_group": expense_group,
            "expense_item": expense_item,
            "requested_amount": requested_decimal,
            "sage_account_link": mapping.sage_account_link,
            "sage_budget_code": budget_row.budget_code,
            "sage_budget_name": budget_row.budget_name,
            "period_date": budget_row.period_date,
            "budget_amount": budget_row.budget_amount,
            "committed_amount": budget_row.committed_amount,
            "available_amount": budget_row.available_amount,
        }
