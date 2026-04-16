from pathlib import Path
import re

p = Path("/opt/workflow/django/er_pricing/views.py")
if not p.exists():
    # fallback: some setups mount code inside container only
    p = Path("/app/er_pricing/views.py")

txt = p.read_text(encoding="utf-8")

# Find inputs_edit editable_fields list
pattern = r"(def inputs_edit\(.*?\):.*?editable_fields\s*=\s*\[)(.*?)(\]\s*)"
m = re.search(pattern, txt, flags=re.S)
if not m:
    raise SystemExit("[ERR] Could not locate inputs_edit editable_fields block.")

head, body, tail = m.group(1), m.group(2), m.group(3)

if "handling_other_usd_m3" not in body:
    print("[OK] handling_other_usd_m3 is already not in editable_fields.")
    print("\n(No changes made)")
    raise SystemExit(0)

# Remove a whole line like: "handling_other_usd_m3",
body2 = re.sub(
    r'^\s*["\']handling_other_usd_m3["\']\s*,\s*\n',
    "",
    body,
    flags=re.M
)

# Fallback if it was inline formatted
if body2 == body:
    body2 = body.replace('"handling_other_usd_m3",', '').replace("'handling_other_usd_m3',", "")

txt2 = txt[:m.start()] + head + body2 + tail + txt[m.end():]
p.write_text(txt2, encoding="utf-8")

print("[OK] Removed handling_other_usd_m3 from inputs_edit editable_fields.")
print(f"[OK] Updated file: {p}")

# Print snippet to confirm
txt_new = p.read_text(encoding="utf-8")
m2 = re.search(pattern, txt_new, flags=re.S)
block = (m2.group(1) + m2.group(2) + m2.group(3)) if m2 else ""
print("\n=== inputs_edit editable_fields (snippet) ===")
print("\n".join(block.splitlines()[:40]))
