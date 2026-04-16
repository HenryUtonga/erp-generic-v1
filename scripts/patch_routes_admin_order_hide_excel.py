from pathlib import Path

views_path = Path("/opt/workflow/django/er_pricing/views.py")
tpl_path = Path("/opt/workflow/django/er_pricing/templates/er_pricing/system_admin_routes.html")

views_text = views_path.read_text()
tpl_text = tpl_path.read_text()

old_order = 'qs = Route.objects.select_related("fuel", "port", "subport", "supplier").order_by("fuel__code", "route_name")'
new_order = '''qs = Route.objects.select_related("fuel", "port", "subport", "supplier").order_by(
        "fuel__code",
        "supplier__name",
        "route_name",
        "port__name",
        "subport__name",
        "transport_mode"
    )'''

if old_order not in views_text:
    raise SystemExit("Route admin ordering block not found.")

views_text = views_text.replace(old_order, new_order, 1)

old_excel_block = """          <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px;">
            <div>
              <div style="font-weight:600; margin-bottom:4px;">Transport mode</div>
              {{ form.transport_mode }}
              {% if form.transport_mode.errors %}<div style="color:#b00020;">{{ form.transport_mode.errors }}</div>{% endif %}
            </div>
            <div>
              <div style="font-weight:600; margin-bottom:4px;">Excel column</div>
              {{ form.excel_column }}
              {% if form.excel_column.errors %}<div style="color:#b00020;">{{ form.excel_column.errors }}</div>{% endif %}
            </div>
          </div>
"""

new_excel_block = """          <div>
            <div style="font-weight:600; margin-bottom:4px;">Transport mode</div>
            {{ form.transport_mode }}
            {% if form.transport_mode.errors %}<div style="color:#b00020;">{{ form.transport_mode.errors }}</div>{% endif %}
          </div>
"""

if old_excel_block not in tpl_text:
    raise SystemExit("Excel column input block not found in template.")

tpl_text = tpl_text.replace(old_excel_block, new_excel_block, 1)

views_path.write_text(views_text)
tpl_path.write_text(tpl_text)

print("Patched:", views_path)
print("Patched:", tpl_path)
