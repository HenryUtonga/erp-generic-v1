#!/usr/bin/env bash
set -euo pipefail

OUT="/opt/workflow/backups/backup_$(date +%Y%m%d)/sage_budget_lines_period_192.tsv"
mkdir -p "$(dirname "$OUT")"

sudo docker compose exec -T web python manage.py shell -c "
from sage_integration.services import SageBudgetService
sql = '''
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
WHERE b.iBudgetPeriodID = 192
ORDER BY a.Account, a.Description;
'''
s = SageBudgetService()
out = s._run_sql(sql)
lines = s._clean_lines(out)
print('\n'.join(lines))
" > "$OUT"

echo "Exported: $OUT"
wc -l "$OUT"
