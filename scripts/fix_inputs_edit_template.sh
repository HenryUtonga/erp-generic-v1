#!/usr/bin/env bash
set -euo pipefail

cd /opt/workflow

# Rewrite the template INSIDE the container to avoid any host/container path confusion.
sudo docker compose exec -T web sh -lc 'cat > /app/er_pricing/templates/er_pricing/inputs_edit.html <<'"'"'EOF'"'"'
{% extends "core/base.html" %}
{% load er_extras %}
{% block title %}{{ fuel.name }} Inputs{% endblock %}

{% block content %}
<div class="container" style="max-width: 1300px;">
  <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:12px; margin:18px 0;">
    <div>
      <h1 style="margin:0;">{{ fuel.name }} Inputs</h1>
      <div style="opacity:.8; margin-top:6px;">
        Run: <b>{{ run.run_date }}</b>
      </div>
    </div>
    <div style="display:flex; gap:10px;">
      <a class="btn btn-light" href="{% url "er_pricing:run_detail" run_id=run.id %}">← Back</a>
    </div>
  </div>

  <div class="card" style="padding:12px;">

  <style>
    .inputs-table-wrap{
      max-height: 75vh;
      overflow: auto;
      border: 1px solid #e6e8eb;
      border-radius: 8px;
    }
    .inputs-table-wrap thead th{
      position: sticky;
      top: 0;
      z-index: 20;
      background: #f4f6f8;
      border-bottom: 2px solid #d8dde3;
      box-shadow: 0 2px 0 rgba(0,0,0,0.04);
    }
    /* keep first two columns frozen */
    .inputs-table-wrap thead th.sticky-col{
      z-index: 30;
    }
    .inputs-table-wrap tbody td.sticky-col{
      position: sticky;
      background: #fff;
      z-index: 10;
    }
    .inputs-table-wrap th.sticky-col:nth-child(2),
    .inputs-table-wrap td.sticky-col:nth-child(2){
      border-right: 2px solid #d8dde3;
    }
  </style>

    <form method="post">
      {% csrf_token %}

      <div class="inputs-table-wrap">
        <table class="table" style="width:100%; border-collapse:collapse; min-width:1200px;">
          <thead>
            <tr style="background:#f4f6f8;">
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:0; background:#f4f6f8;">Col</th>
              <th class="sticky-col" style="text-align:left; padding:10px; position:sticky; left:60px; background:#f4f6f8;">Route</th>
              <th style="text-align:left; padding:10px;">Supplier</th>
              {% for f in editable_fields %}
                <th style="text-align:left; padding:10px;">{{ field_labels|get_item:f|default:f }}</th>
              {% endfor %}
              {% if preview_fields %}
                {% for pf in preview_fields %}
                  <th style="text-align:left; padding:10px; background:#eef6ff;">{{ pf.1 }}</th>
                {% endfor %}
              {% endif %}
            </tr>
          </thead>
          <tbody>
            {% for row in rows %}
            <tr style="border-top:1px solid #e6e8eb;">
              <td class="sticky-col" style="padding:10px; position:sticky; left:0; background:#fff;">
                <b>{{ row.route.excel_column }}</b>
              </td>
              <td class="sticky-col" style="padding:10px; position:sticky; left:60px; background:#fff;">
                {{ row.route.route_name }}
              </td>
              <td style="padding:10px;">{{ row.route.supplier.name }}</td>

              {% for f in editable_fields %}
                <td style="padding:10px;">
                  <input
                    type="text"
                    name="r_{{ row.inp.id }}_{{ f }}"
                    value="{{ row.inp|getattr:f }}"
                    style="width:140px; padding:6px;"
                  />
                </td>
              {% endfor %}

              {% if preview_fields %}
                {% for pf in preview_fields %}
                  <td style="padding:10px; background:#f7fbff;">
                    {{ row.preview|get_item:pf.0|default:"" }}
                  </td>
                {% endfor %}
              {% endif %}
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>

      {% if preview_fields %}
      <div style="margin-top:14px; padding:10px; background:#f7fbff; border:1px solid #dbeafe;">
        <b>Calculated Preview</b>
        <div style="overflow:auto; margin-top:8px;">
          <table class="table" style="width:100%; border-collapse:collapse; min-width:900px;">
            <thead>
              <tr style="background:#eef6ff;">
                <th style="text-align:left; padding:10px;">Col</th>
                <th style="text-align:left; padding:10px;">Route</th>
                {% for pf in preview_fields %}
                  <th style="text-align:left; padding:10px;">{{ pf.1 }}</th>
                {% endfor %}
              </tr>
            </thead>
            <tbody>
              {% for row in rows %}
              <tr style="border-top:1px solid #e6e8eb;">
                <td style="padding:10px;"><b>{{ row.route.excel_column }}</b></td>
                <td style="padding:10px;">{{ row.route.route_name }}</td>
                {% for pf in preview_fields %}
                  <td style="padding:10px;">{{ row.preview|get_item:pf.0|default:"" }}</td>
                {% endfor %}
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
      {% endif %}

      <div style="display:flex; gap:10px; margin-top:12px;">
        <button class="btn btn-light" type="submit" name="action" value="defaults">Reload Defaults</button>
        <button class="btn btn-light" type="submit" name="action" value="check">Check</button>
        <button class="btn btn-primary" type="submit" name="action" value="save">Save and close</button>
        <a class="btn btn-light" href="{% url "er_pricing:run_detail" run_id=run.id %}">Cancel</a>
      </div>
    </form>

  </div>

  <div style="opacity:.7; margin-top:10px; font-size:13px;">
    Tip: numbers only (e.g. 2750, 1.01, 0.74). Blank means “leave as-is”.
  </div>
</div>
{% endblock %}
EOF'

echo "OK: inputs_edit.html rewritten"
