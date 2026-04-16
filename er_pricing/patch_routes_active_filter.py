from pathlib import Path

p = Path("views.py")
s = p.read_text()

needle = "def system_admin_routes(request):"
i = s.find(needle)
if i == -1:
    raise SystemExit("FAILED: cannot find system_admin_routes()")

# Find the line where items queryset is built (we'll replace a small block safely)
# We will inject:
#   show = request.GET.get("show", "active")
#   qs = Route.objects.select_related(...).order_by(...)
#   if show != "all": qs = qs.filter(active=True)
#   items = qs
lines = s.splitlines(True)

# Locate function block start line index
start = None
for idx, line in enumerate(lines):
    if line.startswith("def system_admin_routes(request):"):
        start = idx
        break
if start is None:
    raise SystemExit("FAILED: system_admin_routes not found (line scan)")

# Find first occurrence of "items =" inside this function block
items_idx = None
for idx in range(start, min(start + 260, len(lines))):
    if "items =" in lines[idx]:
        items_idx = idx
        break
if items_idx is None:
    raise SystemExit("FAILED: could not find items = ... inside system_admin_routes")

# Replace that single line with a robust block
indent = "    "
replacement = (
    f"{indent}show = request.GET.get(\"show\", \"active\")  # active|all\n"
    f"{indent}qs = Route.objects.select_related(\"fuel\", \"supplier\", \"port\", \"subport\").order_by(\"fuel__code\", \"supplier__name\", \"route_name\")\n"
    f"{indent}if show != \"all\":\n"
    f"{indent}    qs = qs.filter(active=True)\n"
    f"{indent}items = qs\n"
)

# Remove the old items line only
lines[items_idx:items_idx+1] = [replacement]

p.write_text("".join(lines))
print("OK: system_admin_routes now supports ?show=active (default) and ?show=all")
