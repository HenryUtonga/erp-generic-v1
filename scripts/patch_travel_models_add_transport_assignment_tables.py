from pathlib import Path

path = Path("/opt/workflow/django/travel/models.py")
text = path.read_text()

marker = "\nclass TravelAction(models.Model):\n"

addition = '''
class TravelVehicleAssignment(models.Model):
    travel_request = models.ForeignKey(
        "TravelRequest",
        on_delete=models.CASCADE,
        related_name="vehicle_assignments",
    )
    vehicle_identifier = models.CharField(max_length=100)
    vehicle_type = models.CharField(max_length=50, blank=True, default="")
    is_pool_vehicle = models.BooleanField(default=True)

    assigned_driver_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="travel_vehicle_driver_assignments",
    )
    assigned_driver_name = models.CharField(max_length=255, blank=True, default="")

    trip_fuel_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    local_running_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_fuel_litres = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.travel_request.reference} - {self.vehicle_identifier}"


class TravelTravellerVehicleAssignment(models.Model):
    travel_vehicle_assignment = models.ForeignKey(
        "TravelVehicleAssignment",
        on_delete=models.CASCADE,
        related_name="traveller_links",
    )
    traveller = models.ForeignKey(
        "TravelTraveller",
        on_delete=models.CASCADE,
        related_name="vehicle_links",
    )

    class Meta:
        ordering = ["id"]
        unique_together = [("travel_vehicle_assignment", "traveller")]

    def __str__(self):
        return f"{self.travel_vehicle_assignment} - {self.traveller.full_name}"


'''

if "class TravelVehicleAssignment(models.Model):" in text:
    raise SystemExit("Transport assignment models already exist.")

if marker not in text:
    raise SystemExit("Could not find insertion marker before TravelAction.")

text = text.replace(marker, "\n" + addition + marker, 1)
path.write_text(text)

print(f"Patched: {path}")
