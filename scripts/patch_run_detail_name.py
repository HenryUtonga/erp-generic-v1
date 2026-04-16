from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/templates/er_pricing/run_detail.html")
text = path.read_text()

old_title = '{% block title %}Run {{ run.run_date }}{% endblock %}'
new_title = '{% block title %}{% if run.run_name %}{{ run.run_name }} - {% endif %}Run {{ run.run_date }}{% endblock %}'

old_h1 = '<h1 style="margin:0;">Run: {{ run.run_date }}</h1>'
new_h1 = """<h1 style="margin:0;">
  Run:
  {% if run.run_name %}
    {{ run.run_name }} - {{ run.run_date }}
  {% else %}
    {{ run.run_date }}
  {% endif %}
</h1>"""

if old_title not in text:
    raise SystemExit("Could not find page title block.")

if old_h1 not in text:
    raise SystemExit("Could not find run heading block.")

text = text.replace(old_title, new_title, 1)
text = text.replace(old_h1, new_h1, 1)

path.write_text(text)
print("Patched:", path)
