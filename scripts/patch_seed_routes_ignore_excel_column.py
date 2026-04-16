from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old = """def seed_route_inputs_for_run(run: PricingRun) -> int:
    \"\"\"
    Ensure RoutePricingInput exists for all (fuel, active route) pairs for this run.
    Returns number of newly created rows.
    This is a safety net: run_create should seed, but run_build must self-heal.
    \"\"\"
    import re
    valid_col = re.compile(r"^[A-Z]{1,3}$")
    created_rows = 0

    fuels = FuelProduct.objects.all().order_by("code")
    for f in fuels:
        routes = Route.objects.filter(fuel=f, active=True)
        for r in routes:
            col = (r.excel_column or "").strip().upper()
            if not valid_col.match(col):
                continue
            _obj, created = RoutePricingInput.objects.get_or_create(
                run=run,
                fuel=f,
                route=r,
                defaults={
                    "usd_mwk_rate": Decimal("1.0000"),
                    "is_active": True,
                },
            )
            if created:
                created_rows += 1

    logger.info("Seeded RoutePricingInput for run_id=%s created=%s", run.id, created_rows)
    return created_rows
"""

new = """def seed_route_inputs_for_run(run: PricingRun) -> int:
    \"\"\"
    Ensure RoutePricingInput exists for all (fuel, active route) pairs for this run.
    Returns number of newly created rows.
    This is a safety net: run_create should seed, but run_build must self-heal.

    Important:
    Route seeding must NOT depend on excel_column being present.
    excel_column is spreadsheet metadata, not business identity.
    \"\"\"
    created_rows = 0

    fuels = FuelProduct.objects.all().order_by("code")
    for f in fuels:
        routes = Route.objects.filter(fuel=f, active=True)
        for r in routes:
            _obj, created = RoutePricingInput.objects.get_or_create(
                run=run,
                fuel=f,
                route=r,
                defaults={
                    "usd_mwk_rate": Decimal("1.0000"),
                    "is_active": True,
                },
            )
            if created:
                created_rows += 1

    logger.info("Seeded RoutePricingInput for run_id=%s created=%s", run.id, created_rows)
    return created_rows
"""

if old not in text:
    raise SystemExit("Target seed_route_inputs_for_run block not found. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)
print("Patched:", path)
