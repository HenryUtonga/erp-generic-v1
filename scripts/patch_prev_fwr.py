#!/usr/bin/env python3
import os
import re
import shutil
from datetime import datetime

HOST_FILE = "/opt/workflow/django/er_pricing/engine_buildup.py"
BACKUP_ROOT = "/opt/workflow/backups"

def main():
    if not os.path.exists(HOST_FILE):
        raise SystemExit(f"ERROR: File not found: {HOST_FILE}")

    # Backup (date-stamped folder)
    today = datetime.now().strftime("%Y%m%d")
    backup_dir = os.path.join(BACKUP_ROOT, f"backup_{today}")
    os.makedirs(backup_dir, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(backup_dir, f"engine_buildup.py.{ts}.bak")
    shutil.copy2(HOST_FILE, backup_path)
    print(f"[OK] Backup created: {backup_path}")

    with open(HOST_FILE, "r", encoding="utf-8") as f:
        original = f.read()

    text = original

    # Fix the bug where prev_fwr assignment is accidentally inside a comment line.
    # We want to transform:
    #   # ... route shares)        prev_fwr = FuelWeightedResult.objects.filter(...).first()
    # into:
    #   # ... route shares)
    #   prev_fwr = FuelWeightedResult.objects.filter(...).first()
    pattern = re.compile(
        r"^(?P<indent>\s*)#(?P<comment>.*route shares\))\s+(?P<assign>prev_fwr\s*=\s*FuelWeightedResult\.objects\.filter\(run=prev,\s*fuel=fuel\)\.first\(\))\s*$",
        re.MULTILINE,
    )

    if pattern.search(text):
        text = pattern.sub(r"\g<indent>#\g<comment>\n\g<indent>\g<assign>", text)
        print("[OK] Patched: moved prev_fwr assignment out of comment.")
    else:
        # If it's already fixed or formatted differently, we avoid doing anything destructive.
        print("[INFO] No matching bad comment-line found. Possibly already fixed or formatted differently.")

    if text != original:
        with open(HOST_FILE, "w", encoding="utf-8") as f:
            f.write(text)
        print("[OK] Wrote updated file.")

    # Show a small snippet around build_weighted_iblc_only_for_run for verification
    lines = text.splitlines()
    start_line = None
    for i, line in enumerate(lines):
        if line.startswith("def build_weighted_iblc_only_for_run"):
            start_line = i
            break

    if start_line is None:
        print("[WARN] Could not find function header to show snippet.")
        return 0

    snippet_start = max(0, start_line - 5)
    snippet_end = min(len(lines), start_line + 35)

    print("\n--- Snippet (for verification) ---")
    for n in range(snippet_start, snippet_end):
        print(f"{n+1:5d}: {lines[n]}")
    print("--- End snippet ---\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
