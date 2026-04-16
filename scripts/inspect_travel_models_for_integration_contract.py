from pathlib import Path

for target in [
    "/opt/workflow/django/travel/models.py",
    "/opt/workflow/django/travel/views.py",
    "/opt/workflow/django/travel/forms.py",
]:
    p = Path(target)
    print(f"\n===== {p} =====")
    text = p.read_text()
    for i, line in enumerate(text.splitlines(), start=1):
        if any(key in line for key in [
            "class TravelRequest",
            "class TravelTraveller",
            "estimated_transport_cost",
            "accommodation",
            "allowance_type",
            "travel_mode",
            "cost_code",
            "status =",
            "TravelAction",
            "approve",
            "endorse",
            "request_changes",
            "reject",
        ]):
            print(f"{i:>5} {line}")
