from pathlib import Path

path = Path("/opt/workflow/django/travel/templates/travel/detail.html")
text = path.read_text()

old_head = """                <th>Travel Mode</th>
                <th>Own Car Reg</th>
                <th>Accommodation</th>"""

new_head = """                <th>Travel Mode</th>
                <th>Allowance Type</th>
                <th>Own Car Reg</th>
                <th>Accommodation</th>"""

if old_head not in text:
    raise SystemExit("Header block not found.")

text = text.replace(old_head, new_head, 1)

old_row = """                <td>{{ traveller.get_travel_mode_display|default:"—" }}</td>
                <td>{{ traveller.own_car_reg|default:"—" }}</td>
                <td>{{ traveller.accommodation|default:"—" }}</td>"""

new_row = """                <td>{{ traveller.get_travel_mode_display|default:"—" }}</td>
                <td>{{ traveller.get_allowance_type_display|default:"—" }}</td>
                <td>{{ traveller.own_car_reg|default:"—" }}</td>
                <td>{{ traveller.accommodation|default:"—" }}</td>"""

if old_row not in text:
    raise SystemExit("Row block not found.")

text = text.replace(old_row, new_row, 1)

path.write_text(text)
print(f"Patched: {path}")
