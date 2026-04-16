from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/templates/er_pricing/run_detail.html")
text = path.read_text()

old = """          <tr><td class="lbl">BROKERS COMMISSION</td>
            <td>{{ build.petrol_deemed.BROKERS_COMMISSION|floatformat:2 }}</td><td>{{ build.petrol_actual.BROKERS_COMMISSION|floatformat:2 }}</td>
            <td>{{ build.diesel_deemed.BROKERS_COMMISSION|floatformat:2 }}</td><td>{{ build.diesel_actual.BROKERS_COMMISSION|floatformat:2 }}</td>
            <td>{{ build.paraffin_deemed.BROKERS_COMMISSION|floatformat:2 }}</td><td>{{ build.paraffin_actual.BROKERS_COMMISSION|floatformat:2 }}</td></tr>

          <tr><td class="lbl">GIT INSURANCE</td>
            <td>{{ build.petrol_deemed.GIT_INSURANCE|floatformat:2 }}</td><td>{{ build.petrol_actual.GIT_INSURANCE|floatformat:2 }}</td>
            <td>{{ build.diesel_deemed.GIT_INSURANCE|floatformat:2 }}</td><td>{{ build.diesel_actual.GIT_INSURANCE|floatformat:2 }}</td>
            <td>{{ build.paraffin_deemed.GIT_INSURANCE|floatformat:2 }}</td><td>{{ build.paraffin_actual.GIT_INSURANCE|floatformat:2 }}</td></tr>
"""

new = """"""

if old not in text:
    raise SystemExit("Broker/GIT rows not found. No changes made.")

text = text.replace(old, new, 1)

path.write_text(text)

print("Patched:", path)
