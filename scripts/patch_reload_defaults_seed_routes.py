from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old_start = """        if action == "defaults":
            # Reload Defaults: globals snapshot then negotiated defaults
            fuels = FuelProduct.objects.all().order_by("name")
"""

new_start = """        if action == "defaults":
            # Reload Defaults: globals snapshot then negotiated defaults
            created_rows = seed_route_inputs_for_run(run)
            fuels = FuelProduct.objects.all().order_by("name")
"""

old_msg = """            messages.success(
                request,
                f"Reloaded defaults: globals snapshot updated {fuels_updated} fuels / {route_rows_updated} active rows; negotiated defaults applied to {negotiated_total} routes."
            )
"""

new_msg = """            messages.success(
                request,
                f"Reloaded defaults: created {created_rows} new route rows; globals snapshot updated {fuels_updated} fuels / {route_rows_updated} active rows; negotiated defaults applied to {negotiated_total} routes."
            )
"""

if old_start not in text:
    raise SystemExit("Could not find Reload Defaults start block.")

if old_msg not in text:
    raise SystemExit("Could not find Reload Defaults success message block.")

text = text.replace(old_start, new_start, 1)
text = text.replace(old_msg, new_msg, 1)

path.write_text(text)
print("Patched:", path)

