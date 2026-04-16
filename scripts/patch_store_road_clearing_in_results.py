#!/usr/bin/env python3
import re
import shutil
from datetime import datetime
from pathlib import Path

VIEWS = Path("/opt/workflow/django/er_pricing/views.py")

def die(msg: str, code: int = 1):
    print(f"[ERROR] {msg}")
    raise SystemExit(code)

def main():
    if not VIEWS.exists():
        die(f"views.py not found at {VIEWS}")

    txt = VIEWS.read_text(encoding="utf-8")

    # Safety: if already patched, exit cleanly
    if '"road_tpl": _d(inp.road_tpl)' in txt and '"clearing_handling_tpl": _d(inp.clearing_handling_tpl)' in txt:
        print("[OK] Already contains road_tpl + clearing_handling_tpl saves. No changes needed.")
        return 0

    # Make backup
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = VIEWS.with_suffix(f".py.bak_{ts}")
    shutil.copy2(VIEWS, bak)
    print(f"[OK] Backup created: {bak}")

    patches = [
        # PETROL block
        (
            r'("rail_loss_tpl":\s*petrol_AA27_rail_loss_tpl\(inp\),\s*)',
            r'\1'
            r'                        "road_tpl": _d(inp.road_tpl),\n'
            r'                        "clearing_handling_tpl": _d(inp.clearing_handling_tpl),\n'
        ),
        # GASOIL block
        (
            r'("rail_loss_tpl":\s*gasoil_AA27_rail_loss_tpl\(inp\),\s*)',
            r'\1'
            r'                        "road_tpl": _d(inp.road_tpl),\n'
            r'                        "clearing_handling_tpl": _d(inp.clearing_handling_tpl),\n'
        ),
        # KEROSENE block
        (
            r'("rail_loss_tpl":\s*kerosene_AA27_rail_loss_tpl\(inp\),\s*)',
            r'\1'
            r'                        "road_tpl": _d(inp.road_tpl),\n'
            r'                        "clearing_handling_tpl": _d(inp.clearing_handling_tpl),\n'
        ),
    ]

    new_txt = txt
    applied = 0
    for pattern, repl in patches:
        new_txt2, n = re.subn(pattern, repl, new_txt, flags=re.MULTILINE)
        if n > 0:
            applied += n
            new_txt = new_txt2

    if applied == 0:
        die("Could not find the expected rail_loss_tpl lines inside run_build to patch. File layout may have changed.")

    VIEWS.write_text(new_txt, encoding="utf-8")
    print(f"[OK] Patched views.py: inserted road_tpl + clearing_handling_tpl in {applied} place(s)")
    print(f"[OK] Updated: {VIEWS}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
