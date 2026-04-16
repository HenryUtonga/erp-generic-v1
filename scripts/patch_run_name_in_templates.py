from pathlib import Path

# ---- FILES ----
buildup = Path("/opt/workflow/django/er_pricing/templates/er_pricing/price_buildup.html")
inputs = Path("/opt/workflow/django/er_pricing/templates/er_pricing/inputs_edit.html")

# ---- PATCH BUILDUP PAGE ----
t = buildup.read_text()

old = "Run #{{ run.id }}{% if run.run_date %} • {{ run.run_date }}{% endif %}"
new = """
{% if run.run_name %}
Run: {{ run.run_name }} • {{ run.run_date }}
{% else %}
Run #{{ run.id }} • {{ run.run_date }}
{% endif %}
""".strip()

if old in t:
    t = t.replace(old, new)
    buildup.write_text(t)
    print("Patched price_buildup.html")
else:
    print("No change needed in price_buildup.html")

# ---- PATCH INPUTS PAGE ----
t = inputs.read_text()

old = "Run: <b>{{ run.run_date }}</b>"
new = """
Run:
{% if run.run_name %}
<b>{{ run.run_name }} - {{ run.run_date }}</b>
{% else %}
<b>{{ run.run_date }}</b>
{% endif %}
""".strip()

if old in t:
    t = t.replace(old, new)
    inputs.write_text(t)
    print("Patched inputs_edit.html")
else:
    print("No change needed in inputs_edit.html")

print("Template patch complete.")
