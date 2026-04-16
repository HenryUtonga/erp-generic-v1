#!/usr/bin/env python3

import os
import shutil
from datetime import datetime

HOST_FILE = "/opt/workflow/django/er_pricing/engine_gasoil.py"
BACKUP_ROOT = "/opt/workflow/backups"

def main():

    if not os.path.exists(HOST_FILE):
        print("ERROR: engine_gasoil.py not found")
        return

    # create dated backup folder
    today = datetime.now().strftime("%Y%m%d")
    backup_dir = f"{BACKUP_ROOT}/backup_{today}"
    os.makedirs(backup_dir, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = f"{backup_dir}/engine_gasoil.py.{ts}.bak"

    shutil.copy2(HOST_FILE, backup_file)
    print(f"[OK] Backup created: {backup_file}")

    with open(HOST_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    if ")    pct1 =" not in content:
        print("[INFO] Pattern not found. File may already be fixed.")
        return

    content = content.replace(")    pct1 =", ")\n    pct1 =")

    with open(HOST_FILE, "w", encoding="utf-8") as f:
        f.write(content)

    print("[OK] Newline inserted before pct1.")

    # show verification snippet
    with open(HOST_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()

    print("\n--- Verification Snippet ---\n")

    for i, line in enumerate(lines):
        if "def gasoil_AA39_git_ins_tpl" in line:
            start = max(0, i - 5)
            end = min(len(lines), i + 50)

            for j in range(start, end):
                print(f"{j+1:5d}: {lines[j].rstrip()}")

            break

    print("\n--- End Snippet ---\n")


if __name__ == "__main__":
    main()
