from pathlib import Path

target = Path("/opt/workflow/django/travel/services/travel_numbering.py")
target.parent.mkdir(parents=True, exist_ok=True)

content = '''from django.db.models import Max

from travel.models import TravelRequest


def get_next_travel_number(filing_index):
    """
    Returns the next travel number for the exact filing path.

    This mirrors memo numbering, but for TravelRequest records.
    """
    result = TravelRequest.objects.filter(
        memo__filing_index=filing_index
    ).aggregate(max_number=Max("travel_number"))
    current_max = result["max_number"] or 0
    return current_max + 1


def build_travel_reference(filing_index):
    """
    Builds the final travel reference like:
    Travel/ICT/1/3/7/16
    """
    next_number = get_next_travel_number(filing_index)

    full_path = filing_index.full_path or ""
    if full_path.startswith("MERA/"):
        base_path = full_path.replace("MERA/", "Travel/", 1)
    else:
        base_path = f"Travel/{full_path}"

    return f"{base_path}/{next_number}", next_number
'''

target.write_text(content)
print(f"Wrote: {target}")
