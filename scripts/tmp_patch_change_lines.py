from pathlib import Path
import re

TARGET = Path("er_pricing/views.py")
s = TARGET.read_text().splitlines(True)

out = []
in_func = False
changed = False

for line in s:
    if line.startswith("def compute_change_lines("):
        in_func = True

    if in_func and line.strip() == "# CHANGE formula you gave: (actual / deemed) - 1":
        out.append("        # CHANGE should be an absolute difference (TPL): actual - deemed\n")
        out.append("        # PERCENTAGE_CHANGE should be: (actual - deemed) / deemed\n")
        changed = True
        continue

    # Replace the whole block between `if d_iblc != 0:` and setting deemed/actual lines
    if in_func and re.match(r"\s*if d_iblc != 0:\s*$", line):
        out.append("        if d_iblc != 0:\n")
        out.append("            diff = a_iblc - d_iblc\n")
        out.append("            pct = diff / d_iblc\n")
        out.append("        else:\n")
        out.append("            diff = Decimal(\"0\")\n")
        out.append("            pct = Decimal(\"0\")\n\n")
        out.append("        # Put the change values on BOTH columns so the row prints consistently\n")
        out.append("        deemed[\"CHANGE\"] = diff\n")
        out.append("        actual[\"CHANGE\"] = diff\n")
        out.append("        deemed[\"PERCENTAGE_CHANGE\"] = pct\n")
        out.append("        actual[\"PERCENTAGE_CHANGE\"] = pct\n")
        changed = True

        # Now skip original lines until we exit this function block assignments
        # We will ignore original logic until we hit a blank line after assignments
        # (simple skip mode)
        skip = True
        continue

    # skip old assignment lines if we already rewrote them
    if 'ch = (a_iblc / d_iblc) - Decimal("1")' in line:
        continue
    if 'ch = Decimal("0")' in line:
        continue
    if 'deemed["CHANGE"] = ch' in line or 'actual["CHANGE"] = ch' in line:
        continue
    if 'deemed["PERCENTAGE_CHANGE"] = ch' in line or 'actual["PERCENTAGE_CHANGE"] = ch' in line:
        continue

    # End function when next def starts at column 0
    if in_func and line.startswith("def ") and not line.startswith("def compute_change_lines"):
        in_func = False

    out.append(line)

TARGET.write_text("".join(out))

print("PATCH DONE. changed=", changed)
if not changed:
    raise SystemExit("Patch did not match expected patterns. Open the function and patch manually.")
