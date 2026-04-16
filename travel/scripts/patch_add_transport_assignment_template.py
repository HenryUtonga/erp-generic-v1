from pathlib import Path

path = Path("/opt/workflow/django/travel/templates/travel/detail.html")
text = path.read_text()

if "Transport Assignment (Transport Officer)" in text:
    print("Transport assignment section already exists. No changes made.")
    raise SystemExit(0)

insertion_point = """{% if travel.vehicle_assignments.all %}
      <div class="travel-card" style="padding:22px;">
        <h3 style="margin-bottom:16px;">Vehicle Assignments</h3>
"""

if insertion_point not in text:
    raise SystemExit("Could not find insertion point for vehicle assignments block.")

new_section = """
{% if is_transport_officer and travel.status == "APPROVED" %}
<div class="travel-card" style="padding:22px;">
  <h3 style="margin-bottom:16px;">Transport Assignment (Transport Officer)</h3>

  <form method="post">
    {% csrf_token %}
    <input type="hidden" name="form_name" value="transport_assignment">

    <div class="travel-table-wrap">
      <table class="travel-table">
        <thead>
          <tr>
            <th>#</th>
            <th>Vehicle</th>
            <th>Vehicle Type</th>
            <th>Driver</th>
            <th>Driver Name</th>
            <th>Notes</th>
          </tr>
        </thead>
        <tbody>
          {% for form in assignment_formset %}
          <tr>
            <td>{{ forloop.counter }}</td>
            <td>{{ form.vehicle_identifier }}</td>
            <td>{{ form.vehicle_type }}</td>
            <td>{{ form.assigned_driver_user }}</td>
            <td>{{ form.assigned_driver_name }}</td>
            <td>{{ form.notes }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>

    <div class="travel-actions" style="margin-top:16px;">
      <button type="submit" class="btn btn-primary">Save Transport Assignments</button>
    </div>
  </form>
</div>
{% endif %}
"""

text = text.replace(insertion_point, new_section + insertion_point, 1)

path.write_text(text)
print("Updated detail.html with transport assignment section")
