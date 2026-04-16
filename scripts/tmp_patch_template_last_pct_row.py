from pathlib import Path
import re

p = Path("er_pricing/templates/er_pricing/run_detail.html")
s = p.read_text()

rows = list(re.finditer(r"<tr><td class=\"lbl\">Percentage Change</td>.*?</tr>", s, flags=re.S))
if not rows:
    raise SystemExit("No 'Percentage Change' rows found in template.")

last = rows[-1]
block = last.group(0)

# Replace only inside the last row
block2 = block.replace("PERCENTAGE_CHANGE", "PCT_CHANGE_PUMP")

if block2 == block:
    raise SystemExit("Last Percentage Change row did not contain PERCENTAGE_CHANGE to replace.")

s = s[:last.start()] + block2 + s[last.end():]
p.write_text(s)
print("OK: Last Percentage Change row now uses PCT_CHANGE_PUMP")
