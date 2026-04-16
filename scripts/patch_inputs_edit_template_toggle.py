#!/usr/bin/env python3
from pathlib import Path

T = Path("/opt/workflow/django/er_pricing/templates/er_pricing/inputs_edit.html")
s = T.read_text(encoding="utf-8").splitlines(True)

out = []
inserted_link = False
added_cols = False

for line in s:
    # Add Show All / Active Only link near the Back button (line with Back button anchor)
    if (not inserted_link) and 'href="{% url "er_pricing:run_detail" run_id=run.id %}"' in line and "← Back" in line:
        out.append(line)
        out.append('      {% if show_all %}\n')
        out.append('        <a class="btn btn-light" href="?show=active">Show active only</a>\n')
        out.append('      {% else %}\n')
        out.append('        <a class="btn btn-light" href="?show=all">Show all (incl. inactive)</a>\n')
        out.append('      {% endif %}\n')
        inserted_link = True
        continue

    # Add new header columns after Supplier
    if (not added_cols) and '<th style="text-align:left; padding:10px;">Supplier</th>' in line:
        out.append(line)
        out.append('              <th style="text-align:left; padding:10px;">Status</th>\n')
        out.append('              <th style="text-align:left; padding:10px;">Toggle</th>\n')
        continue

    # Add status + toggle cells after supplier cell
    if '<td style="padding:10px;">{{ row.route.supplier.name }}</td>' in line:
        out.append(line)
        out.append('              <td style="padding:10px;">\n')
        out.append('                {% if row.inp.is_active %}\n')
        out.append('                  <span style="display:inline-block; padding:2px 8px; border-radius:999px; background:#ecfdf5; color:#065f46; font-size:12px; font-weight:600;">ACTIVE</span>\n')
        out.append('                {% else %}\n')
        out.append('                  <span style="display:inline-block; padding:2px 8px; border-radius:999px; background:#fef2f2; color:#991b1b; font-size:12px; font-weight:600;">INACTIVE</span>\n')
        out.append('                {% endif %}\n')
        out.append('              </td>\n')
        out.append('              <td style="padding:10px;">\n')
        out.append('                <button class="btn btn-light" type="submit" name="action" value="toggle"\n')
        out.append('                        formaction="" formmethod="post"\n')
        out.append('                        onclick="document.getElementById(\'inp_id_field\').value=\'{{ row.inp.id }}\';">\n')
        out.append('                  {% if row.inp.is_active %}Deactivate{% else %}Activate{% endif %}\n')
        out.append('                </button>\n')
        out.append('              </td>\n')
        continue

    # Grey inactive rows (only meaningful when show_all)
    if '<tr style="border-top:1px solid #e6e8eb;">' in line:
        out.append('            <tr style="border-top:1px solid #e6e8eb; {% if show_all and not row.inp.is_active %}opacity:.45;{% endif %}">\n')
        continue

    out.append(line)

# Add a hidden inp_id field right after CSRF token
final = []
added_hidden = False
for line in out:
    final.append(line)
    if (not added_hidden) and "{% csrf_token %}" in line:
        final.append('      <input type="hidden" id="inp_id_field" name="inp_id" value="" />\n')
        added_hidden = True

T.write_text("".join(final), encoding="utf-8")
print("[OK] Patched inputs_edit.html: added show_all link + status + toggle button + grey inactive rows")
print(f"[OK] Updated: {T}")
