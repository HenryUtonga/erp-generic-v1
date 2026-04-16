from pathlib import Path

path = Path("/opt/workflow/django/travel/templates/travel/detail.html")

content = r'''{% extends "core/base_internal.html" %}

{% block title %}Travel Request {{ travel.reference }} | MERA MIS{% endblock %}

{% block content %}
<style>
.travel-wrapper{
max-width:1100px;
margin:auto;
}

.travel-card{
border:1px solid #e6eaee;
border-radius:14px;
background:white;
padding:32px;
margin-bottom:20px;
}

.travel-meta-grid{
display:grid;
grid-template-columns:repeat(3, 1fr);
gap:16px;
margin-bottom:22px;
}

.travel-meta-card{
background:#ffffff;
border:1px solid #e6eaee;
border-radius:10px;
padding:14px 16px;
}

.travel-meta-title{
font-size:.78rem;
font-weight:700;
text-transform:uppercase;
letter-spacing:.4px;
color:#6b7280;
margin-bottom:6px;
}

.travel-meta-value{
font-size:1rem;
font-weight:600;
color:#111827;
}

.travel-grid{
display:grid;
grid-template-columns:180px 1fr;
gap:14px 20px;
align-items:start;
}

.travel-label{
font-weight:600;
color:#374151;
font-size:.95rem;
}

.travel-display-field{
background:#ffffff;
border:1px solid #d6dbe1;
border-radius:8px;
padding:10px 12px;
min-height:42px;
display:flex;
align-items:center;
width:100%;
}

.travel-table-wrap{
overflow-x:auto;
border:1px solid #e6eaee;
border-radius:10px;
background:#fff;
}

.travel-table{
width:100%;
border-collapse:collapse;
font-size:.95rem;
}

.travel-table th,
.travel-table td{
padding:12px 14px;
border-bottom:1px solid #eef2f6;
vertical-align:top;
text-align:left;
}

.travel-table th{
background:#f8fafc;
font-weight:700;
color:#374151;
}

.travel-table tr:last-child td{
border-bottom:none;
}

.travel-actions{
display:flex;
flex-wrap:wrap;
gap:10px;
margin-top:20px;
}

.travel-form-row{
margin-bottom:18px;
}

.travel-form-row label{
display:block;
font-weight:600;
margin-bottom:8px;
color:#374151;
}

.travel-form-row input,
.travel-form-row textarea{
width:100%;
border:1px solid #d6dbe1;
border-radius:8px;
padding:10px 12px;
min-height:42px;
background:#fff;
}

.travel-form-row textarea{
min-height:120px;
}

.status-chip{
display:inline-flex;
align-items:center;
padding:6px 12px;
border-radius:999px;
font-size:12px;
font-weight:700;
letter-spacing:.2px;
}

.status-draft{
background:#f3f4f6;
color:#374151;
}

.status-submitted{
background:#e0f2fe;
color:#0369a1;
}

.status-endorsed{
background:#fef3c7;
color:#92400e;
}

.status-approved{
background:#dcfce7;
color:#166534;
}

.status-rejected{
background:#fee2e2;
color:#991b1b;
}

.status-amendments_requested{
background:#fff7ed;
color:#9a3412;
}

.status-cancelled{
background:#e5e7eb;
color:#4b5563;
}

.workflow-banner{
display:flex;
justify-content:space-between;
align-items:center;
gap:16px;
background:#ffffff;
border:1px solid #e6eaee;
border-radius:12px;
padding:16px 18px;
margin-bottom:18px;
}

.workflow-banner-left{
display:flex;
flex-direction:column;
gap:4px;
}

.workflow-banner-title{
font-size:.82rem;
font-weight:700;
text-transform:uppercase;
letter-spacing:.4px;
color:#6b7280;
}

.workflow-banner-value{
font-size:1.02rem;
font-weight:700;
color:#111827;
}

.workflow-role-chip{
display:inline-flex;
align-items:center;
padding:6px 12px;
border-radius:999px;
font-size:12px;
font-weight:700;
letter-spacing:.2px;
border:1px solid #dbe4ee;
background:#f8fafc;
color:#334155;
}

.workflow-role-endorser{
background:#eff6ff;
border-color:#bfdbfe;
color:#1d4ed8;
}

.workflow-role-approver{
background:#f0fdf4;
border-color:#bbf7d0;
color:#166534;
}

@media (max-width: 768px){
.travel-grid{
grid-template-columns:1fr;
}
.travel-meta-grid{
grid-template-columns:1fr;
}
.workflow-banner{
flex-direction:column;
align-items:flex-start;
}
}
</style>

<div class="container-fluid py-4">
  <div class="travel-wrapper">

    <h2 style="font-weight:700">Travel Review</h2>
    <p style="color:#6b7280;margin-bottom:24px">
      Reference: <strong>{{ travel.reference }}</strong>
    </p>

    <div class="travel-card">

      {% if messages %}
      <div style="margin-bottom:20px;">
        {% for message in messages %}
          <div style="
            padding:14px 16px;
            border-radius:10px;
            margin-bottom:10px;
            font-weight:600;
            border:2px solid {% if message.tags == 'success' %}#86efac{% elif message.tags == 'error' %}#fca5a5{% elif message.tags == 'warning' %}#fcd34d{% else %}#93c5fd{% endif %};
            background:{% if message.tags == 'success' %}#f0fdf4{% elif message.tags == 'error' %}#fef2f2{% elif message.tags == 'warning' %}#fffbeb{% else %}#eff6ff{% endif %};
            color:{% if message.tags == 'success' %}#166534{% elif message.tags == 'error' %}#991b1b{% elif message.tags == 'warning' %}#92400e{% else %}#1d4ed8{% endif %};
          ">
            {{ message }}
          </div>
        {% endfor %}
      </div>
      {% endif %}

      <div class="workflow-banner">
        <div class="workflow-banner-left">
          <div class="workflow-banner-title">Current Workflow Position</div>
          <div class="workflow-banner-value">{{ next_step_label }}</div>
        </div>

        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          {% if is_approver %}
          <span class="workflow-role-chip workflow-role-approver">Approver View</span>
          {% elif is_endorser %}
          <span class="workflow-role-chip workflow-role-endorser">Endorser View</span>
          {% endif %}

          <span class="status-chip status-{{ travel.status|lower }}">
            {{ travel.get_status_display }}
          </span>
        </div>
      </div>

      <div class="travel-meta-grid">
        <div class="travel-meta-card">
          <div class="travel-meta-title">Memo Reference</div>
          <div class="travel-meta-value">{{ travel.memo.reference }}</div>
        </div>
        <div class="travel-meta-card">
          <div class="travel-meta-title">Current Holder</div>
          <div class="travel-meta-value">
            {% if travel.current_holder %}
              {{ travel.current_holder.get_full_name|default:travel.current_holder.username }}
            {% else %}
              —
            {% endif %}
          </div>
        </div>
        <div class="travel-meta-card">
          <div class="travel-meta-title">Next Step</div>
          <div class="travel-meta-value">{{ next_step_label }}</div>
        </div>
      </div>

      <div class="travel-card" style="padding:22px;">
        <div class="travel-grid">
          <div class="travel-label">Purpose of Travel</div>
          <div><div class="travel-display-field">{{ travel.purpose_of_travel }}</div></div>

          <div class="travel-label">Team Leader</div>
          <div><div class="travel-display-field">{% if travel.team_leader %}{{ travel.team_leader.get_full_name|default:travel.team_leader.username }}{% else %}{{ travel.team_leader_name|default:"—" }}{% endif %}</div></div>

          <div class="travel-label">Grade</div>
          <div><div class="travel-display-field">{{ travel.team_leader_grade|default:"—" }}</div></div>

          <div class="travel-label">Travel Mode</div>
          <div><div class="travel-display-field">{{ travel.get_travel_mode_display }}</div></div>

          <div class="travel-label">Own Car Registration</div>
          <div><div class="travel-display-field">{{ travel.own_car_reg|default:"-" }}</div></div>

          <div class="travel-label">Destination</div>
          <div><div class="travel-display-field">{{ travel.destination|default:"-" }}</div></div>

          <div class="travel-label">Departure Date</div>
          <div><div class="travel-display-field">{{ travel.departure_date }}</div></div>

          <div class="travel-label">Return Date</div>
          <div><div class="travel-display-field">{{ travel.return_date }}</div></div>

          <div class="travel-label">Number of Nights</div>
          <div><div class="travel-display-field">{{ travel.number_of_nights }}</div></div>

          <div class="travel-label">Accommodation</div>
          <div><div class="travel-display-field">{{ travel.get_accommodation_type_display }}</div></div>

          <div class="travel-label">Signature Name</div>
          <div><div class="travel-display-field">{{ travel.signature_name|default:"—" }}</div></div>
        </div>
      </div>

      <div class="travel-card" style="padding:22px;">
        <h3 style="margin-bottom:16px;">Allowance Summary</h3>
        <div class="travel-table-wrap">
          <table class="travel-table">
            <tbody>
              <tr><th>Total Commutation</th><td>{{ travel.total_commutation }}</td></tr>
              <tr><th>Total Subsistence</th><td>{{ travel.total_subsistence }}</td></tr>
              <tr><th>Total Out of Pocket</th><td>{{ travel.total_out_of_pocket }}</td></tr>
              <tr><th>Estimated Transport Cost</th><td>{{ travel.estimated_transport_cost }}</td></tr>
              <tr><th>Grand Total</th><td><strong>{{ travel.grand_total }}</strong></td></tr>
            </tbody>
          </table>
        </div>
      </div>

      {% if travel.travellers.all %}
      <div class="travel-card" style="padding:22px;">
        <h3 style="margin-bottom:16px;">Travellers</h3>
        <div class="travel-table-wrap">
          <table class="travel-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Grade</th>
                <th>Nights</th>
                <th>Cost Code</th>
                <th>Line Total</th>
              </tr>
            </thead>
            <tbody>
              {% for traveller in travel.travellers.all %}
              <tr>
                <td>{{ traveller.full_name }}</td>
                <td>{{ traveller.grade }}</td>
                <td>{{ traveller.number_of_nights }}</td>
                <td>{{ traveller.cost_code }}</td>
                <td>{{ traveller.line_total }}</td>
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
      {% endif %}

      <div class="travel-card" style="padding:22px;">
        <h3 style="margin-bottom:16px;">Action Trail</h3>
        {% if actions %}
        <div class="travel-table-wrap">
          <table class="travel-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Action</th>
                <th>By</th>
                <th>From</th>
                <th>To</th>
                <th>Comment</th>
              </tr>
            </thead>
            <tbody>
              {% for action in actions %}
              <tr>
                <td>{{ action.created_at|date:"d M Y H:i" }}</td>
                <td>{{ action.get_action_display }}</td>
                <td>{{ action.action_by }}</td>
                <td>{{ action.from_user|default:"—" }}</td>
                <td>{{ action.to_user|default:"—" }}</td>
                <td>{{ action.comment|default:"—" }}</td>
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
        {% else %}
        <p style="color:#6b7280">No actions yet.</p>
        {% endif %}
      </div>

      {% if can_endorse or can_request_changes or can_reject or can_approve %}
      <div class="travel-card" style="padding:22px;">
        <h3 style="margin-bottom:16px;">Workflow Action</h3>

        <form method="post" action="{% url 'travel:workflow_action' travel.id %}">
          {% csrf_token %}

          <div class="travel-form-row">
            <label for="id_comment">Comment</label>
            <textarea id="id_comment" name="comment" placeholder="Write your comment here..."></textarea>
          </div>

          <div class="travel-actions">
            {% if can_endorse %}
            <button type="submit" name="action_type" value="endorse" class="btn btn-success">Endorse</button>
            {% endif %}

            {% if can_approve %}
            <button type="submit" name="action_type" value="approve" class="btn btn-success">Approve</button>
            {% endif %}

            {% if can_request_changes %}
            <button type="submit" name="action_type" value="request_changes" class="btn btn-warning">Request Amendments</button>
            {% endif %}

            {% if can_reject %}
            <button type="submit" name="action_type" value="reject" class="btn btn-danger">Reject</button>
            {% endif %}

            <a href="{% url 'travel:list' %}" class="btn btn-outline-secondary">Back to Travel Dashboard</a>
          </div>
        </form>
      </div>
      {% endif %}

    </div>
  </div>
</div>

<script>
document.addEventListener("DOMContentLoaded", function () {
  const workflowForm = document.querySelector('form[action*="/travel/"][action*="/action/"]');
  if (!workflowForm) return;

  workflowForm.addEventListener("keydown", function (event) {
    if (event.key !== "Enter") return;

    const target = event.target;
    const tag = (target.tagName || "").toLowerCase();
    const type = (target.type || "").toLowerCase();

    if (tag === "textarea") return;
    if (type === "submit" || type === "button") return;
    if (type === "select-one") return;

    event.preventDefault();

    const approveBtn = workflowForm.querySelector('button[type="submit"][name="action_type"][value="approve"]');
    const endorseBtn = workflowForm.querySelector('button[type="submit"][name="action_type"][value="endorse"]');
    const submitBtn = approveBtn || endorseBtn;

    if (submitBtn) {
      submitBtn.click();
    } else {
      workflowForm.requestSubmit();
    }
  });
});
</script>
{% endblock %}
'''

path.write_text(content)
print(f"Patched: {path}")
