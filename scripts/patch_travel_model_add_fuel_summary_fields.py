from pathlib import Path

path = Path("/opt/workflow/django/travel/models.py")
text = path.read_text()

marker = '    estimated_transport_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)\n'

addition = '''    vehicles_required = models.PositiveIntegerField(default=0)
    drivers_required = models.PositiveIntegerField(default=0)
    company_car_users = models.PositiveIntegerField(default=0)
    pool_passengers = models.PositiveIntegerField(default=0)
    estimated_trip_fuel_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    estimated_local_running_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    estimated_total_fuel_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
'''

if marker not in text:
    raise SystemExit("Could not find estimated_transport_cost field marker.")

if "estimated_total_fuel_litres" in text:
    raise SystemExit("Fuel summary fields already exist.")

text = text.replace(marker, marker + addition, 1)
path.write_text(text)

print(f"Patched: {path}")
