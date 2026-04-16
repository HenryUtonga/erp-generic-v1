from pathlib import Path

months = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

lines = []
run_id = 1
for year in range(2023, 2027):
    for month_index, month_name in enumerate(months, start=1):
        if year == 2026 and month_index > 2:
            break
        run_name = f"{month_name} {year} APM Build"
        lines.append(
            f"UPDATE er_pricing_pricingrun "
            f"SET run_name = '{run_name}' "
            f"WHERE id = {run_id};"
        )
        run_id += 1

sql = """BEGIN;
{updates}
DELETE FROM er_pricing_pricingrun
WHERE id > 35;
COMMIT;
""".format(updates="\n".join(lines))

path = Path("/opt/workflow/seed_run_names_and_trim_runs.sql")
path.write_text(sql)

print("Created:", path)
print("Will rename run IDs 1..38 and delete run IDs 39..49")
