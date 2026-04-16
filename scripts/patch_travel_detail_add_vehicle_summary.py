from pathlib import Path

path = Path("/opt/workflow/django/travel/views.py")
text = path.read_text()

old_context = '''            "can_approve": can_approve,
            "next_step_label": next_step_label,
        },
    )
'''

new_context = '''            "can_approve": can_approve,
            "next_step_label": next_step_label,
            "vehicle_summary": _travel_vehicle_summary(travel),
        },
    )
'''

if old_context not in text:
    raise SystemExit("travel_detail context block not found.")

text = text.replace(old_context, new_context, 1)
path.write_text(text)
print(f"Patched: {path}")
