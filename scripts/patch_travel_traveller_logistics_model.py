from pathlib import Path

path = Path("/opt/workflow/django/travel/models.py")
text = path.read_text()


# ---------------------------------------------------
# REMOVE travel-level logistics fields
# ---------------------------------------------------

remove_fields = [
    "travel_mode = models.CharField",
    "own_car_reg = models.CharField",
    "departure_date = models.DateField",
    "return_date = models.DateField",
    "number_of_nights = models.PositiveIntegerField",
    "accommodation_type = models.CharField",
    "destination = models.CharField",
]

lines = text.splitlines()
new_lines = []

for line in lines:
    if any(field in line for field in remove_fields):
        continue
    new_lines.append(line)

text = "\n".join(new_lines)


# ---------------------------------------------------
# ADD traveller-level logistics fields
# ---------------------------------------------------

insert_marker = "class TravelTraveller(models.Model):"

parts = text.split(insert_marker)

before = parts[0]
after = insert_marker + parts[1]

addition = """
    # ---- Travel Logistics (per traveller) ----
    destination = models.CharField(max_length=255, blank=True, default="")

    departure_date = models.DateField(null=True, blank=True)
    return_date = models.DateField(null=True, blank=True)

    travel_mode = models.CharField(
        max_length=30,
        choices=[
            ("COMPANY_CAR", "Company Car"),
            ("PRIVATE_CAR", "Private Car"),
            ("BUS", "Bus"),
            ("AIR", "Air"),
            ("OTHER", "Other"),
        ],
        default="COMPANY_CAR",
    )

    own_car_reg = models.CharField(max_length=50, blank=True, default="")

    accommodation = models.CharField(
        max_length=50,
        blank=True,
        default=""
    )
"""

after = after.replace(
    "travel_request = models.ForeignKey(",
    addition + "\n    travel_request = models.ForeignKey(",
    1
)

text = before + after

path.write_text(text)

print("Travel traveller logistics fields added.")
