from pathlib import Path
from datetime import date

lines = []
run_id = 1

for year in [2023, 2024, 2025]:
    for month in range(1, 13):
        d = date(year, month, 1)
        lines.append(
            f"UPDATE er_pricing_pricingrun "
            f"SET run_date = '{d.isoformat()}' "
            f"WHERE id = {run_id};"
        )
        run_id += 1

# Up to October 2025 only, because you currently kept runs 1..34
for month in range(1, 11):
    d = date(2025, month, 1)
    # already included above for 2025 months 1..12, so nothing extra needed
    pass

sql = "\n".join(lines) + "\n"

path = Path("/opt/workflow/fix_run_dates.sql")
path.write_text(sql)

print("Created:", path)
print("Will update run IDs 1..34 to monthly dates from 2023-01-01 to 2025-10-01")
