#!/usr/bin/env bash
set -euo pipefail

sudo docker compose exec -T web bash -lc '
set -e
FILE=/app/er_pricing/templates/er_pricing/price_buildup.html
TS=$(date +%Y%m%d_%H%M%S)

cp -a "$FILE" "${FILE}.bak_${TS}"
echo "Backup created: ${FILE}.bak_${TS}"

python - << "PY"
from pathlib import Path

p = Path("/app/er_pricing/templates/er_pricing/price_buildup.html")
lines = p.read_text().splitlines(True)

out = []
i = 0

while i < len(lines):
    line = lines[i]

    # Fix THEAD block
    if "<thead>" in line:
        out.append(line)
        i += 1

        # Skip everything until </thead>
        while i < len(lines) and "</thead>" not in lines[i]:
            i += 1

        # Insert clean header
        out.append("          <tr>\n")
        out.append("            <th style=\"width: 380px;\">ITEM</th>\n")
        out.append("            {% for fuel_code, block in fuels %}\n")
        out.append("              <th style=\"text-align:right;\">{{ fuel_code|title }}</th>\n")
        out.append("            {% endfor %}\n")
        out.append("          </tr>\n")

        # Append </thead>
        if i < len(lines):
            out.append(lines[i])
            i += 1

        continue

    out.append(line)
    i += 1

text = "".join(out)

# Remove duplicated stray lines (we saw extra </tr> + {% endfor %})
text = text.replace(
    "            {% endfor %}\n              </tr>\n            {% endfor %}\n",
    "            {% endfor %}\n"
)

p.write_text(text)
print("Template repaired successfully.")
PY

echo
echo "== VERIFY THEAD BLOCK =="
nl -ba "$FILE" | sed -n "40,75p"

echo
echo "== VERIFY no stray get_item:key in THEAD =="
grep -n "get_item:key" "$FILE" || true
'
