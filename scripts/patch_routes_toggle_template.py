from pathlib import Path

p = Path("/app/er_pricing/templates/er_pricing/system_admin_routes.html")
s = p.read_text()

if "{% if show" in s:
    print("OK: toggle styling already present")
    raise SystemExit(0)

s = s.replace(
    '<a class="btn btn-sm btn-light" href="/er-pricing/system-admin/routes/?show=active">Active</a>',
    '{% if show != "all" %}<a class="btn btn-sm btn-primary" href="/er-pricing/system-admin/routes/?show=active">Active</a>{% else %}<a class="btn btn-sm btn-light" href="/er-pricing/system-admin/routes/?show=active">Active</a>{% endif %}'
)

s = s.replace(
    '<a class="btn btn-sm btn-light" href="/er-pricing/system-admin/routes/?show=all">All</a>',
    '{% if show == "all" %}<a class="btn btn-sm btn-primary" href="/er-pricing/system-admin/routes/?show=all">All</a>{% else %}<a class="btn btn-sm btn-light" href="/er-pricing/system-admin/routes/?show=all">All</a>{% endif %}'
)

p.write_text(s)
print("OK: toggle styling updated")