from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/templates/er_pricing/run_create.html")
text = path.read_text()

old = """      <div style="display:grid; gap:12px;">
        <div>
          <label style="display:block; font-weight:600; margin-bottom:6px;">Run date</label>
          {{ form.run_date }}
        </div>
"""

new = """      <div style="display:grid; gap:12px;">
        <div>
          <label style="display:block; font-weight:600; margin-bottom:6px;">Run name</label>
          {{ form.run_name }}
        </div>
        <div>
          <label style="display:block; font-weight:600; margin-bottom:6px;">Run date</label>
          {{ form.run_date }}
        </div>
"""

if old not in text:
    raise SystemExit("Target block not found. No changes made.")

text = text.replace(old, new, 1)

path.write_text(text)

print("Patched:", path)
