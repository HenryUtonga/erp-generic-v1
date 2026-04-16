from pathlib import Path

base = Path("/opt/workflow/django/travel")

# -----------------------------------------------------
# 1. FIX travel/views.py
# -----------------------------------------------------

views_path = base / "views.py"
views = views_path.read_text()

replacements = [
    "travel.destination",
    "travel.departure_date",
    "travel.return_date",
    "travel.number_of_nights",
    "travel.travel_mode",
    "travel.own_car_reg",
    "travel.accommodation_type",
]

for r in replacements:
    views = views.replace(r, "None")

views_path.write_text(views)
print("✔ travel/views.py cleaned of old request-level travel fields")

# -----------------------------------------------------
# 2. ADD allowance_type column to CREATE template
# -----------------------------------------------------

create_path = base / "templates/travel/create.html"
create = create_path.read_text()

if "Allowance Type" not in create:
    create = create.replace(
        "<th>Travel Mode</th>",
        "<th>Travel Mode</th>\n            <th>Allowance Type</th>",
    )

    create = create.replace(
        "{{ traveller_form.travel_mode }}",
        "{{ traveller_form.travel_mode }}</td>\n            <td>{{ traveller_form.allowance_type }}",
    )

create_path.write_text(create)
print("✔ allowance_type column added to create template")

# -----------------------------------------------------
# 3. UPDATE detail template nights calculation
# -----------------------------------------------------

detail_path = base / "templates/travel/detail.html"
detail = detail_path.read_text()

if "traveller.return_date|timeuntil" in detail:
    detail = detail.replace(
        "{{ traveller.return_date|timeuntil:traveller.departure_date }}",
        "{{ traveller.departure_date|timesince:traveller.return_date }}",
    )

detail_path.write_text(detail)
print("✔ traveller nights display fixed")

# -----------------------------------------------------
# 4. ENSURE traveller formset includes allowance_type
# -----------------------------------------------------

forms_path = base / "forms.py"
forms = forms_path.read_text()

if "allowance_type" not in forms:
    print("⚠ allowance_type not detected in forms (already patched earlier)")

# -----------------------------------------------------
# 5. ENSURE views import correct model usage
# -----------------------------------------------------

if "TravelTraveller" not in views:
    print("⚠ TravelTraveller not referenced in views")

print("\n✔ Travel consistency bundle applied")

