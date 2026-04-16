#!/usr/bin/env python3
import os
import re
import shutil
from datetime import datetime

HOST_FILE = "/opt/workflow/django/er_pricing/engine_gasoil.py"
BACKUP_ROOT = "/opt/workflow/backups"

OLD_BLOCK_RE = re.compile(
    r"""
(?P<pct1>\s*pct1\s*=\s*\(_d\(inp\.duty_tpl\)\s*or\s*ZERO\)\s*/\s*Decimal\('100'\)\s*\n)
(?P<pct2>\s*pct2\s*=\s*\(_d\(inp\.excise_duty_tpl\)\s*or\s*ZERO\)\s*/\s*Decimal\('100'\)\s*\n)
(?P<base014>\s*base_014\s*=\s*\(_d\(inp\.aa41_tpl\)\s*or\s*ZERO\)\s*\+\s*\(_d\(inp\.aa42_tpl\)\s*or\s*ZERO\)\s*\n)
""",
    re.VERBOSE,
)

NEW_BLOCK = (
    "    pct1 = _d(getattr(inp, \"git_pct_main\", None))\n"
    "    pct2 = _d(getattr(inp, \"git_pct_tax\", None))\n"
    "    base_014 = (_d(inp.duty_tpl) or ZERO) + (_d(inp.excise_duty_tpl) or ZERO)\n"
)

def main():
    if not os.path.exists(HOST_FILE):
        raise SystemExit(f"ERROR: File not found: {HOST_FILE}")

    # Backup (date-stamped folder)
    today = datetime.now().strftime("%Y%m%d")
    backup_dir = os.path.join(BACKUP_ROOT, f"backup_{today}")
    os.makedirs(backup_dir, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(backup_dir, f"engine_gasoil.py.{ts}.bak")
    shutil.copy2(HOST_FILE, backup_path)
    print(f"[OK] Backup created: {backup_path}")

    with open(HOST_FILE, "r", encoding="utf-8") as f:
        original = f.read()

    # Patch only inside gasoil_AA39_git_ins_tpl by replacing the exact 3-line block
    if not OLD_BLOCK_RE.search(original):
        print("[ERROR] Expected AA39 pct/base block not found. No changes made.")
        print("        (Maybe the function has already been edited or formatting differs.)")
        return 2

    patched = OLD_BLOCK_RE.sub(NEW_BLOCK, original, count=1)

    if patched == original:
        print("[INFO] No change detected after substitution.")
        return 0

    with open(HOST_FILE, "w", encoding="utf-8") as f:
        f.write(patched)
    print("[OK] Patched engine_gasoil.py to use git_pct_main/git_pct_tax and base_014=(duty+excise).")

    # Show a small snippet for verification (function area)
    lines = patched.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.startswith("def gasoil_AA39_git_ins_tpl"):
            start = i
            break
    if start is None:
        print("[WARN] Could not find function header to show snippet.")
        return 0

    snippet_start = max(0, start - 5)
    snippet_end = min(len(lines), start + 60)

    print("\n--- Snippet (verify AA39) ---")
    for n in range(snippet_start, snippet_end):
        print(f"{n+1:5d}: {lines[n]}")
    print("--- End snippet ---\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

