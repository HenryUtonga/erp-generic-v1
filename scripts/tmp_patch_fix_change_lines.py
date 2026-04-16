from pathlib import Path

TARGET = Path("er_pricing/views.py")
lines = TARGET.read_text().splitlines(True)

out = []
in_block = False
patched = False

for line in lines:
    # start of the broken function
    if line.strip().startswith("def compute_change_lines("):
        in_block = True
        patched = True

        # Write a clean, correct implementation
        out.append("    def compute_change_lines(code: str, deemed: dict, actual: dict):\n")
        out.append("        # Change = Actual - Deemed\n")
        out.append("        d_iblc = _d(deemed.get('IBLC_BT_LL'))\n")
        out.append("        a_iblc = _d(actual.get('IBLC_BT_LL'))\n")
        out.append("\n")
        out.append("        change = a_iblc - d_iblc\n")
        out.append("        if d_iblc != 0:\n")
        out.append("            pct = change / d_iblc\n")
        out.append("        else:\n")
        out.append("            pct = Decimal('0')\n")
        out.append("\n")
        out.append("        deemed['CHANGE'] = change\n")
        out.append("        actual['CHANGE'] = change\n")
        out.append("        deemed['PERCENTAGE_CHANGE'] = pct\n")
        out.append("        actual['PERCENTAGE_CHANGE'] = pct\n")
        out.append("\n")
        continue

    # skip old broken lines until next function starts
    if in_block:
        if line.strip().startswith("def apply_price_stabilization("):
            in_block = False
            out.append(line)  # keep apply_price_stabilization line
        else:
            continue
    else:
        out.append(line)

if not patched:
    raise SystemExit("Did not find compute_change_lines() to patch.")

TARGET.write_text("".join(out))
print("OK: compute_change_lines() repaired.")
