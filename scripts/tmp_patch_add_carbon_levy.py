from pathlib import Path
import re

# ----------------------------
# 1) Patch models.py
# ----------------------------
models_path = Path("er_pricing/models.py")
s = models_path.read_text()

# Find PriceBuildUpResult model block
m = re.search(r"class\s+PriceBuildUpResult\(models\.Model\):", s)
if not m:
    raise SystemExit("Could not find PriceBuildUpResult in models.py")

# Insert field after an existing levy field to keep it tidy.
# We'll insert after 'storage_levy_tpl' if it exists; otherwise after 'road_levy_tpl'.
insert_after_candidates = [
    r"^\s*storage_levy_tpl\s*=\s*models\.DecimalField.*$",
    r"^\s*road_levy_tpl\s*=\s*models\.DecimalField.*$",
]

lines = s.splitlines(True)
out = []
inserted = False

for line in lines:
    out.append(line)
    if inserted:
        continue

    for pat in insert_after_candidates:
        if re.match(pat, line):
            # avoid double insert
            if "carbon_levy_tpl" in s:
                inserted = True
                break

            out.append(
                "    carbon_levy_tpl = models.DecimalField(max_digits=20, decimal_places=6, default=0)\n"
            )
            inserted = True
            break

if "carbon_levy_tpl" not in "".join(out):
    raise SystemExit("Failed to insert carbon_levy_tpl (pattern mismatch).")

models_path.write_text("".join(out))
print("OK: models.py patched (carbon_levy_tpl added)")

# ----------------------------
# 2) Patch views.py mappings (run_build + buildup_inputs_all recompute)
# ----------------------------
views_path = Path("er_pricing/views.py")
v = views_path.read_text().splitlines(True)

def ensure_line_after(anchor_pat, new_line, content_lines, label):
    out2 = []
    done = False
    anchor_re = re.compile(anchor_pat)
    for ln in content_lines:
        out2.append(ln)
        if (not done) and anchor_re.search(ln):
            # do not duplicate
            if any(new_line.strip() == x.strip() for x in content_lines):
                done = True
                continue
            out2.append(new_line)
            done = True
    if not done:
        raise SystemExit(f"Could not patch {label}: anchor not found.")
    return out2, done

# In run_build(), after pbr.storage_levy_tpl = bui.ac23 (or after carbon levy nearby)
v, _ = ensure_line_after(
    r"pbr\.storage_levy_tpl\s*=\s*bui\.ac23",
    "        pbr.carbon_levy_tpl = bui.ac25\n",
    v,
    "views.py run_build carbon levy mapping"
)

# In buildup_inputs_all recompute section:
# Find where it is setting pbr.storage_levy_tpl = ui_row.ac23 or pbr.storage_levy_tpl = ...
# We’ll anchor after the BuildUpInputs(...) block is created, but safest is after pbr.storage_levy_tpl if present.
v_text = "".join(v)
if "pbr.storage_levy_tpl" in v_text:
    v, _ = ensure_line_after(
        r"pbr\.storage_levy_tpl\s*=\s*(bui|ui_row)\.ac23",
        "            pbr.carbon_levy_tpl = ui_row.ac25\n",
        v,
        "views.py buildup_inputs_all carbon levy mapping"
    )
else:
    # fallback: after pbr.road_levy_tpl assignment
    v, _ = ensure_line_after(
        r"pbr\.road_levy_tpl\s*=\s*(bui|ui_row)\.ac20",
        "            pbr.carbon_levy_tpl = ui_row.ac25\n",
        v,
        "views.py buildup_inputs_all carbon levy mapping (fallback)"
    )

views_path.write_text("".join(v))
print("OK: views.py patched (carbon levy assigned in run_build + buildup_inputs_all)")
print("DONE: Now run makemigrations + migrate.")
