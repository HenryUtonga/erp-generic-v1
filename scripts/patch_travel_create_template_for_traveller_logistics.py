from pathlib import Path

path = Path("/opt/workflow/django/travel/templates/travel/create.html")

content = r'''{% extends "core/base_internal.html" %}

{% block title %}{% if editing %}Edit Travel Request{% else %}Create Travel Request{% endif %}{% endblock %}

{% block content %}
<style>

.memo-wrapper{
max-width:1400px;
margin:auto;
}

.memo-card{
border:1px solid #e6eaee;
border-radius:14px;
background:white;
padding:32px;
}

.memo-section{
background:#fbfcfd;
border:1px solid #e6eaee;
border-radius:12px;
padding:22px;
margin-bottom:24px;
}

.memo-section-header{
display:flex;
justify-content:space-between;
align-items:center;
margin-bottom:18px;
border-bottom:1px solid #e9edf2;
padding-bottom:10px;
}

.memo-section-title{
font-weight:700;
font-size:1.05rem;
color:#1f2937;
}

.memo-section-badge{
font-size:11px;
font-weight:600;
letter-spacing:.3px;
text-transform:uppercase;
background:#f2f5f8;
border:1px solid #e4e8ec;
padding:4px 10px;
border-radius:999px;
color:#6b7280;
}

.memo-grid{
display:grid;
grid-template-columns:180px 1fr;
gap:14px 20px;
align-items:center;
}

.memo-label{
font-weight:600;
color:#374151;
font-size:.95rem;
}

.memo-value input,
.memo-value select,
.memo-value textarea{
width:100%;
border:1px solid #d6dbe1;
border-radius:8px;
padding:8px 10px;
min-height:42px;
}

.memo-value textarea{
min-height:120px;
}

.memo-help{
font-size:12px;
color:#6b7280;
margin-top:4px;
}

.memo-actions{
display:flex;
gap:10px;
margin-top:20px;
flex-wrap:wrap;
}

.travel-table{
width:100%;
border-collapse:collapse;
background:#fff;
border:1px solid #e6eaee;
border-radius:10px;
overflow:hidden;
}

.travel-table th,
.travel-table td{
padding:12px 10px;
border-bottom:1px solid #eef2f6;
vertical-align:middle;
text-align:left;
}

.travel-table th{
background:#f8fafc;
font-weight:700;
color:#374151;
font-size:.92rem;
}

.travel-table tr:last-child td{
border-bottom:none;
}

.travel-table input,
.travel-table select,
.travel-table textarea{
width:100%;
border:1px solid #d6dbe1;
border-radius:8px;
padding:8px 10px;
min-height:40px;
background:#fff;
}

.travel-table .readonly-cell{
background:#f8fafc;
border:1px solid #d6dbe1;
border-radius:8px;
padding:8px 10px;
min-height:40px;
display:flex;
align-items:center;
color:#374151;
}

@media (max-width: 768px){
.memo-grid{
grid-template-columns:1fr;
}
.travel-table{
display:block;
overflow-x:auto;
white-space:nowrap;
}
}

</style>

<div class="container-fluid py-4">
<div class="memo-wrapper">

{% if editing %}
<h2 style="font-weight:700">Edit Travel Request</h2>
<p style="color:#6b7280;margin-bottom:24px">
Editing existing travel request: <strong>{{ travel.reference }}</strong>
</p>
{% else %}
<h2 style="font-weight:700">Create Travel Request</h2>
<p style="color:#6b7280;margin-bottom:24px">
Continue travel processing for approved memo: <strong>{{ memo.reference }}</strong>
</p>
{% endif %}

<div class="memo-card">

<form method="post" novalidate>
{% csrf_token %}
{{ traveller_formset.management_form }}

{% if form.non_field_errors or form.errors or traveller_formset.non_form_errors %}
<div style="margin-bottom:20px; border:2px solid #fecaca; background:#fef2f2; color:#991b1b; border-radius:10px; padding:14px 16px;">
  <div style="font-weight:700; margin-bottom:8px;">Please correct the following:</div>

  {% if form.non_field_errors %}
    {% for error in form.non_field_errors %}
      <div>• {{ error }}</div>
    {% endfor %}
  {% endif %}

  {% if traveller_formset.non_form_errors %}
    {% for error in traveller_formset.non_form_errors %}
      <div>• {{ error }}</div>
    {% endfor %}
  {% endif %}

  {% for field in form %}
    {% if field.errors %}
      {% for error in field.errors %}
        <div>• {{ field.label }}: {{ error }}</div>
      {% endfor %}
    {% endif %}
  {% endfor %}

  {% for traveller_form in traveller_formset %}
    {% for field in traveller_form %}
      {% if field.errors %}
        {% for error in field.errors %}
          <div>• Traveller {{ forloop.parentloop.counter }} / {{ field.label }}: {{ error }}</div>
        {% endfor %}
      {% endif %}
    {% endfor %}
  {% endfor %}
</div>
{% endif %}

<div class="memo-section">

<div class="memo-section-header">
<div class="memo-section-title">Travel Header</div>
<div class="memo-section-badge">Section 1</div>
</div>

<div class="memo-grid">

<div class="memo-label">Travel Reference</div>
<div class="memo-value">
<input type="text" class="form-control" value="{{ preview_reference|default:'Will be assigned on save' }}" readonly>
</div>

<div class="memo-label">Memo Reference</div>
<div class="memo-value">
<input type="text" class="form-control" value="{{ memo.reference|default:'No memo linked' }}" readonly>
</div>

<div class="memo-label">Purpose of Travel</div>
<div class="memo-value">
{{ form.purpose_of_travel }}
</div>

<div class="memo-label">Team Leader</div>
<div class="memo-value">
{{ form.team_leader }}
<div class="memo-help">Select MERA staff member leading the trip</div>
</div>

<div class="memo-label">Signature Name</div>
<div class="memo-value">
{{ form.signature_name }}
</div>

</div>
</div>

<div class="memo-section">

<div class="memo-section-header">
<div class="memo-section-title">Travellers and Travel Logistics</div>
<div class="memo-section-badge">Section 2</div>
</div>

<p class="memo-help" style="margin-bottom:14px;">
Each traveller must have their own destination, travel dates, travel mode, accommodation, and rates.
Number of nights is calculated automatically from departure and return dates.
</p>

<table class="travel-table">
    <thead>
        <tr>
            <th>#</th>
            <th>Internal User</th>
            <th>Full Name</th>
            <th>Destination</th>
            <th>Departure</th>
            <th>Return</th>
            <th>Nights</th>
            <th>Travel Mode</th>
            <th>Own Car Reg</th>
            <th>Accommodation</th>
            <th>T &amp; T</th>
            <th>Commutation</th>
            <th>Subsistence</th>
            <th>Out of Pocket</th>
            <th>Cost Code</th>
        </tr>
    </thead>
    <tbody>
        {% for traveller_form in traveller_formset %}
        <tr>
            <td>{{ forloop.counter }}</td>
            <td>{{ traveller_form.internal_user }}</td>
            <td>{{ traveller_form.full_name }}</td>
            <td>{{ traveller_form.destination }}</td>
            <td>{{ traveller_form.departure_date }}</td>
            <td>{{ traveller_form.return_date }}</td>
            <td>{{ traveller_form.number_of_nights }}</td>
            <td>{{ traveller_form.travel_mode }}</td>
            <td>{{ traveller_form.own_car_reg }}</td>
            <td>{{ traveller_form.accommodation }}</td>
            <td>{{ traveller_form.t_and_t_category }}</td>
            <td>{{ traveller_form.commutation_rate }}</td>
            <td>{{ traveller_form.subsistence_rate }}</td>
            <td>{{ traveller_form.out_of_pocket_rate }}</td>
            <td>{{ traveller_form.cost_code }}</td>
        </tr>
        {% endfor %}
    </tbody>
</table>

</div>

<div class="memo-actions">
<button type="submit" name="action_type" value="submit" class="btn btn-success">
Submit Travel Request
</button>

<button type="submit" name="action_type" value="draft" class="btn btn-secondary">
Save Draft
</button>

<button type="submit" name="action_type" value="cancel" class="btn btn-outline-danger">
Cancel Travel
</button>

<a href="{% url 'travel:list' %}" class="btn btn-outline-secondary">
Back to Travel Dashboard
</a>
</div>

</form>

</div>
</div>
</div>

<script>
document.addEventListener("DOMContentLoaded", function () {
  const form = document.querySelector("form[method='post']");
  if (!form) return;

  form.addEventListener("keydown", function (event) {
    if (event.key !== "Enter") return;

    const target = event.target;
    const tag = (target.tagName || "").toLowerCase();
    const type = (target.type || "").toLowerCase();

    if (tag === "textarea") return;
    if (type === "submit" || type === "button") return;

    event.preventDefault();

    const submitBtn = form.querySelector('button[type="submit"][name="action_type"][value="submit"]');
    if (submitBtn) {
      submitBtn.click();
    } else {
      form.requestSubmit();
    }
  });
});
</script>

{% endblock %}
'''

path.write_text(content)
print(f"Patched: {path}")
