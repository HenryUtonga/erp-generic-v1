from pathlib import Path

path = Path("/opt/workflow/django/travel/templates/travel/create.html")
text = path.read_text()

old_head = """            <th>Travel Mode</th>
            <th>Own Car Reg</th>
            <th>Accommodation</th>
            <th>T &amp; T</th>"""

new_head = """            <th>Travel Mode</th>
            <th>Allowance Type</th>
            <th>Own Car Reg</th>
            <th>Accommodation</th>
            <th>T &amp; T</th>"""

if old_head not in text:
    raise SystemExit("Header block not found.")

text = text.replace(old_head, new_head, 1)

old_row = """            <td>{{ traveller_form.travel_mode }}</td>
            <td>{{ traveller_form.own_car_reg }}</td>
            <td>{{ traveller_form.accommodation }}</td>
            <td>{{ traveller_form.t_and_t_category }}</td>"""

new_row = """            <td>{{ traveller_form.travel_mode }}</td>
            <td>{{ traveller_form.allowance_type }}</td>
            <td>{{ traveller_form.own_car_reg }}</td>
            <td>{{ traveller_form.accommodation }}</td>
            <td>{{ traveller_form.t_and_t_category }}</td>"""

if old_row not in text:
    raise SystemExit("Row block not found.")

text = text.replace(old_row, new_row, 1)

path.write_text(text)
print(f"Patched: {path}")
