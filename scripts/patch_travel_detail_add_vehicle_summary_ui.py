from pathlib import Path

path = Path("/opt/workflow/django/travel/templates/travel/detail.html")
text = path.read_text()

anchor = '''      <div class="travel-card" style="padding:22px;">
        <h3 style="margin-bottom:16px;">Allowance Summary</h3>
'''

insert_block = '''      <div class="travel-card" style="padding:22px;">
        <h3 style="margin-bottom:16px;">Travel Logistics Summary</h3>
        <div class="travel-table-wrap">
          <table class="travel-table">
            <tbody>
              <tr><th>Total Travellers</th><td>{{ vehicle_summary.total_travellers }}</td></tr>
              <tr><th>Company Car Users</th><td>{{ vehicle_summary.company_car_users }}</td></tr>
              <tr><th>Pool Passengers</th><td>{{ vehicle_summary.pool_passengers }}</td></tr>
              <tr><th>Vehicles Required</th><td>{{ vehicle_summary.vehicles_required }}</td></tr>
              <tr><th>Drivers Required</th><td>{{ vehicle_summary.drivers_required }}</td></tr>
              <tr><th>Accommodation Required</th><td>{{ vehicle_summary.accommodation_required_count }}</td></tr>
            </tbody>
          </table>
        </div>
      </div>

'''

if anchor not in text:
    raise SystemExit("Allowance Summary anchor not found.")

text = text.replace(anchor, insert_block + anchor, 1)
path.write_text(text)
print(f"Patched: {path}")
