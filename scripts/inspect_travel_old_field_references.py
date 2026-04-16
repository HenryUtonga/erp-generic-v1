from pathlib import Path
import re

base = Path("/opt/workflow/django/travel")
patterns = [
    "travel_mode",
    "own_car_reg",
    "departure_date",
    "return_date",
    "number_of_nights",
    "accommodation_type",
    "destination",
]

for file in sorted(base.rglob("*")):
    if file.is_file() and file.suffix in {".py", ".html"}:
        text = file.read_text(errors="ignore")
        hits = []
        for p in patterns:
            if p in text:
                hits.append(p)
        if hits:
            print(f"\n=== {file} ===")
            for p in hits:
                print(f"  -> {p}")
