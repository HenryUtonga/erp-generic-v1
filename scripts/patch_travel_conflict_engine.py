from pathlib import Path

path = Path("/opt/workflow/django/travel/forms.py")
text = path.read_text()

import_line = "from .models import TravelRequest, TravelTraveller\n"
if import_line in text and "from django.db.models import Q" not in text:
    text = text.replace(
        import_line,
        "from .models import TravelRequest, TravelTraveller\nfrom django.db.models import Q\n",
        1,
    )

old_block = '''        if departure_date and return_date:
            cleaned["number_of_nights"] = (return_date - departure_date).days
        else:
            cleaned["number_of_nights"] = 0
'''

new_block = '''        if departure_date and return_date:
            cleaned["number_of_nights"] = (return_date - departure_date).days
        else:
            cleaned["number_of_nights"] = 0

        # ---- TRAVEL CONFLICT ENGINE ----
        if internal_user and departure_date and return_date:
            conflicts = TravelTraveller.objects.filter(
                internal_user=internal_user
            ).exclude(pk=self.instance.pk).filter(
                Q(departure_date__lte=return_date) &
                Q(return_date__gte=departure_date)
            )

            if conflicts.exists():
                conflict = conflicts.first()
                ref = conflict.travel_request.reference
                raise forms.ValidationError(
                    f"{internal_user} is already scheduled for travel "
                    f"({conflict.departure_date} to {conflict.return_date}) "
                    f"on {ref}."
                )
'''

if old_block not in text:
    raise SystemExit("Target block not found. Patch aborted.")

text = text.replace(old_block, new_block, 1)

path.write_text(text)
print(f"Patched: {path}")
