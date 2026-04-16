from pathlib import Path

p = Path('/app/er_pricing/templates/er_pricing/inputs_edit.html')
s = p.read_text(encoding='utf-8', errors='ignore')

old_card = '<div class="card" style="padding:12px; overflow:auto;">'
if old_card not in s:
    raise SystemExit('ERROR: Expected card div not found: ' + old_card)

css_block = """<div class=\"card\" style=\"padding:12px;\">

  <style>
    .inputs-table-wrap{
      max-height: 75vh;
      overflow: auto;
      border: 1px solid #e6e8eb;
      border-radius: 8px;
    }
    .inputs-table-wrap thead th{
      position: sticky;
      top: 0;
      z-index: 20;
      background: #f4f6f8;
    }
    /* keep first two columns frozen */
    .inputs-table-wrap thead th.sticky-col{
      z-index: 30;
    }
    .inputs-table-wrap tbody td.sticky-col{
      position: sticky;
      background: #fff;
      z-index: 10;
    }
  </style>

  <div class=\"inputs-table-wrap\">"""

s = s.replace(old_card, css_block, 1)

marker = '</table>'
pos = s.find(marker)
if pos == -1:
    raise SystemExit('ERROR: Could not find </table> to close wrapper')

# close wrapper after FIRST </table> (main inputs table)
s = s[:pos+len(marker)] + '\n  </div>\n' + s[pos+len(marker):]

p.write_text(s, encoding='utf-8')
print('OK: Patched', p)
