from pathlib import Path
import re

# ----------------------------
# 1) Patch models.py
# ----------------------------
models_path = Path("er_pricing/models.py")
s = models_path.read_text()

m = re.search(r"class\s+PriceBuildUpResult\(models\.Model\):", s)
if not m:
    raise SystemExit("Could not find PriceBuildUpResult in models.py")

if "under_recovery_tpl" in s:
    print("models.py already has under_recovery_tpl (skipping insert)")
else:
    lines = s.splitlines(True)
    out = []
    inserted = False

    # Insert after iblc_loss_recovery_tpl (closest logical place)
    for line in lines:
        out.append(line)
        if (not inserted) and re.match(r"^\s*iblc_loss_recovery_tpl\s*=\s*models\.DecimalField.*$", line):
            out.append("    under_recovery_tpl = models.DecimalField(max_digits=20, decimal_places=6, default=0)\n")
            inserted = True

    if not inserted:
        raise SystemExit("Failed to insert under_recovery_tpl (anchor not found).")

    models_path.write_text("".join(out))
    print("OK: models.py patched (under_recovery_tpl added)")

# ----------------------------
# 2) Patch views.py mappings
# ----------------------------
views_path = Path("er_pricing/views.py")
v_lines = views_path.read_text().splitlines(True)
v_text = "".join(v_lines)

def insert_after(anchor_regex, new_line):
    nonlocal_v = []
    done = False
    r = re.compile(anchor_regex)
    for ln in v_lines:
        nonlocal_v.append(ln)
        if (not done) and r.search(ln):
            # avoid duplicates
            if new_line.strip() in v_text:
                done = True
                continue
            nonlocal_v.append(new_line)
            done = True
    if not done:
        raise SystemExit(f"Anchor not found for: {anchor_regex}")
    return nonlocal_v

# run_build: after iblc_loss_recovery assignment
if "pbr.under_recovery_tpl" not in v_text:
    v_lines = insert_after(
        r"pbr\.iblc_loss_recovery_tpl\s*=\s*bui\.ac26",
        "        pbr.under_recovery_tpl = bui.ac27\n",
    )

# buildup_inputs_all recompute: after iblc_loss_recovery assignment
v_text = "".join(v_lines)
if "pbr.under_recovery_tpl" not in v_text:
    v_lines = insert_after(
        r"pbr\.iblc_loss_recovery_tpl\s*=\s*ui_row\.ac26",
        "            pbr.under_recovery_tpl = ui_row.ac27\n",
    )

views_path.write_text("".join(v_lines))
print("OK: views.py patched (under_recovery_tpl mapped in run_build + buildup_inputs_all)")
print("DONE: Now run makemigrations + migrate.")
