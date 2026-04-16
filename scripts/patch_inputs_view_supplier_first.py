from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/templates/er_pricing/inputs_edit.html")
text = path.read_text()

old = """            <tr style="background:#f4f6f8;">
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:0; background:#f4f6f8;">Col</th>
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:60px; background:#f4f6f8;">Route</th>
              <th style="text-align:left; padding:10px;">Supplier</th>
              <th style="text-align:left; padding:10px;">Status</th>
"""

new = """            <tr style="background:#f4f6f8;">
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:0; background:#f4f6f8;">Supplier</th>
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:150px; background:#f4f6f8;">Route</th>
              <th style="text-align:left; padding:10px;">Col</th>
              <th style="text-align:left; padding:10px;">Status</th>
"""

old2 = """              <td class="sticky-col" style="padding:10px; position:sticky; left:0; background:#fff;">
                <b>{{ row.route.excel_column }}</b>
              </td>
              <td class="sticky-col" style="padding:10px; position:sticky; left:60px; background:#fff;">
                {{ row.route.route_name }}
              </td>
              <td style="padding:10px;">{{ row.route.supplier.name }}</td>
              <td style="padding:10px;">
"""

new2 = """              <td class="sticky-col" style="padding:10px; position:sticky; left:0; background:#fff; min-width:130px;">
                <b>{{ row.route.supplier.name }}</b>
              </td>
              <td class="sticky-col" style="padding:10px; position:sticky; left:150px; background:#fff; min-width:170px;">
                {{ row.route.route_name }}
              </td>
              <td style="padding:10px;"><b>{{ row.route.excel_column }}</b></td>
              <td style="padding:10px;">
"""

if old not in text:
    raise SystemExit("Header block not found. No changes made.")

if old2 not in text:
    raise SystemExit("Row block not found. No changes made.")

text = text.replace(old, new, 1)
text = text.replace(old2, new2, 1)

path.write_text(text)
print("Patched:", path)
