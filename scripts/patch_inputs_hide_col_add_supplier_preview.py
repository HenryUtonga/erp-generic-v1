from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/templates/er_pricing/inputs_edit.html")
text = path.read_text()

old_main_header = """            <tr style="background:#f4f6f8;">
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:0; background:#f4f6f8;">Supplier</th>
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:150px; background:#f4f6f8;">Route</th>
              <th style="text-align:left; padding:10px;">Col</th>
              <th style="text-align:left; padding:10px;">Status</th>
"""

new_main_header = """            <tr style="background:#f4f6f8;">
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:0; background:#f4f6f8;">Supplier</th>
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:150px; background:#f4f6f8;">Route</th>
              <th style="text-align:left; padding:10px;">Status</th>
"""

old_main_row = """              <td class="sticky-col" style="padding:10px; position:sticky; left:0; background:#fff; min-width:130px;">
                <b>{{ row.route.supplier.name }}</b>
              </td>
              <td class="sticky-col" style="padding:10px; position:sticky; left:150px; background:#fff; min-width:170px;">
                {{ row.route.route_name }}
              </td>
              <td style="padding:10px;"><b>{{ row.route.excel_column }}</b></td>
              <td style="padding:10px;">
"""

new_main_row = """              <td class="sticky-col" style="padding:10px; position:sticky; left:0; background:#fff; min-width:130px;">
                <b>{{ row.route.supplier.name }}</b>
              </td>
              <td class="sticky-col" style="padding:10px; position:sticky; left:150px; background:#fff; min-width:170px;">
                {{ row.route.route_name }}
              </td>
              <td style="padding:10px;">
"""

old_preview_header = """                <tr>
                  <th style="position:sticky; top:0; z-index:5; background:#eef6ff; text-align:left; padding:10px; width:70px; border-bottom:1px solid #dbeafe;">
                    Col
                  </th>
                  <th style="position:sticky; top:0; z-index:5; background:#eef6ff; text-align:left; padding:10px; width:220px; border-bottom:1px solid #dbeafe;">
                    Route
                  </th>
"""

new_preview_header = """                <tr>
                  <th style="position:sticky; top:0; z-index:5; background:#eef6ff; text-align:left; padding:10px; width:180px; border-bottom:1px solid #dbeafe;">
                    Supplier
                  </th>
                  <th style="position:sticky; top:0; z-index:5; background:#eef6ff; text-align:left; padding:10px; width:220px; border-bottom:1px solid #dbeafe;">
                    Route
                  </th>
"""

old_preview_row = """                  <tr>
                    <td style="position:sticky; left:0; z-index:4; background:#ffffff; padding:10px; border-bottom:1px solid #f0f2f5; width:70px;">
                      <b>{{ row.route.excel_column }}</b>
                    </td>

                    <td style="position:sticky; left:70px; z-index:4; background:#ffffff; padding:10px; border-bottom:1px solid #f0f2f5; width:220px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;"
                        title="{{ row.route.route_name }}">
                      {{ row.route.route_name }}
                    </td>
"""

new_preview_row = """                  <tr>
                    <td style="position:sticky; left:0; z-index:4; background:#ffffff; padding:10px; border-bottom:1px solid #f0f2f5; width:180px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;"
                        title="{{ row.route.supplier.name }}">
                      <b>{{ row.route.supplier.name }}</b>
                    </td>

                    <td style="position:sticky; left:180px; z-index:4; background:#ffffff; padding:10px; border-bottom:1px solid #f0f2f5; width:220px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;"
                        title="{{ row.route.route_name }}">
                      {{ row.route.route_name }}
                    </td>
"""

for old, new, label in [
    (old_main_header, new_main_header, "main header"),
    (old_main_row, new_main_row, "main row"),
    (old_preview_header, new_preview_header, "preview header"),
    (old_preview_row, new_preview_row, "preview row"),
]:
    if old not in text:
        raise SystemExit(f"{label} block not found.")
    text = text.replace(old, new, 1)

path.write_text(text)
print("Patched:", path)
