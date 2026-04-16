#!/usr/bin/env python3
import os
import re
import shutil
from datetime import datetime

HOST_FILE = "/opt/workflow/django/er_pricing/models.py"
BACKUP_ROOT = "/opt/workflow/backups"

FIELD_BLOCK = """
    # GIT insurance percentages (entered via Negotiated Terms)
    # Stored as decimals (e.g. 0.0035 for 0.35%)
    git_pct_main = models.DecimalField(max_digits=10, decimal_places=6, default=Decimal("0.003500"))
    git_pct_tax  = models.DecimalField(max_digits=10, decimal_places=6, default=Decimal("0.001400"))
"""

def backup_file(path: str) -> str:
    today = datetime.now().strftime("%Y%m%d")
    backup_dir = os.path.join(BACKUP_ROOT, f"backup_{today}")
    os.makedirs(backup_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(backup_dir, f"models.py.{ts}.bak")
    shutil.copy2(path, backup_path)
    return backup_path

def ensure_decimal_import(txt: str) -> str:
    # If Decimal already imported, do nothing
    if re.search(r"\bfrom\s+decimal\s+import\s+Decimal\b", txt):
        return txt

    # Prefer to insert after other imports near top
    lines = txt.splitlines(True)
    insert_at = None
    for i, line in enumerate(lines):
        # Insert after the last "import ..." or "from ... import ..." line at top section
        if re.match(r"^\s*(from\s+\S+\s+import\s+.+|import\s+\S+)", line):
            insert_at = i + 1
        # Stop scanning imports once models are imported (typical structure)
        if "from django.db import models" in line:
            # keep scanning a little further for other imports
            continue
        if insert_at is not None and i > 60:
            break

    if insert_at is None:
        insert_at = 0

    lines.insert(insert_at, "from decimal import Decimal\n")
    return "".join(lines)

def routepricinginput_has_fields(block: str) -> bool:
    return ("git_pct_main" in block) or ("git_pct_tax" in block)

def main():
    if not os.path.exists(HOST_FILE):
        raise SystemExit(f"ERROR: File not found: {HOST_FILE}")

    backup_path = backup_file(HOST_FILE)
    print(f"[OK] Backup created: {backup_path}")

    txt = open(HOST_FILE, "r", encoding="utf-8").read()
    txt2 = ensure_decimal_import(txt)

    # Find the RoutePricingInput class block boundaries (simple approach):
    # locate "class RoutePricingInput(" start, then insert fields before next "class " at same indent.
    m = re.search(r"^class\s+RoutePricingInput\s*\(\s*models\.Model\s*\)\s*:\s*$", txt2, flags=re.MULTILINE)
    if not m:
        print("[ERROR] Could not find class RoutePricingInput(models.Model):")
        return 2

    start = m.start()

    # find end of class by next top-level class definition
    m2 = re.search(r"^class\s+\w+\s*\(\s*models\.Model\s*\)\s*:\s*$", txt2[m.end():], flags=re.MULTILINE)
    if m2:
        end = m.end() + m2.start()
    else:
        end = len(txt2)

    class_block = txt2[start:end]
    if routepricinginput_has_fields(class_block):
        print("[INFO] git_pct_main/git_pct_tax already appear in RoutePricingInput; no change made.")
        return 0

    # Insert the field block after excise_duty_tpl if present; else after duty_tpl; else after route_share_pct; else near top of class.
    insert_pos = None
    for anchor in [
        r"^\s*excise_duty_tpl\s*=\s*models\.DecimalField.*$",
        r"^\s*duty_tpl\s*=\s*models\.DecimalField.*$",
        r"^\s*route_share_pct\s*=\s*models\.DecimalField.*$",
    ]:
        ma = re.search(anchor, class_block, flags=re.MULTILINE)
        if ma:
            # insert after this line
            line_end = class_block.find("\n", ma.end())
            if line_end == -1:
                line_end = len(class_block)
            insert_pos = start + line_end + 1
            break

    if insert_pos is None:
        # fallback: insert right after class declaration line
        decl_line_end = txt2.find("\n", m.end())
        insert_pos = decl_line_end + 1 if decl_line_end != -1 else m.end()

    out = txt2[:insert_pos] + FIELD_BLOCK + txt2[insert_pos:]

    with open(HOST_FILE, "w", encoding="utf-8") as f:
        f.write(out)

    print("[OK] Added git_pct_main and git_pct_tax to RoutePricingInput model.")

    # Show a small snippet for verification
    lines = out.splitlines()
    # find class again and show ~60 lines
    for i, line in enumerate(lines):
        if line.strip().startswith("class RoutePricingInput"):
            s = max(0, i)
            e = min(len(lines), i + 80)
            print("\n--- Snippet (verify model fields) ---")
            for j in range(s, e):
                print(f"{j+1:5d}: {lines[j]}")
            print("--- End snippet ---\n")
            break

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
