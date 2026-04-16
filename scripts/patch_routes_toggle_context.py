from pathlib import Path

p = Path("/app/er_pricing/views.py")
s = p.read_text()

needle = 'return render(request, "er_pricing/system_admin_routes.html", {'
i = s.find(needle)
if i == -1:
    raise SystemExit("FAILED: cannot find render() for system_admin_routes template")

# Only patch inside the first ~400 chars after the render() call
window = s[i:i+500]
if '"show": show' in window:
    print("OK: show already passed (no change)")
    raise SystemExit(0)

if '"items": qs,' not in window:
    # Fallback: patch the first occurrence in the file (safe enough for now)
    if '"items": qs,' not in s:
        raise SystemExit('FAILED: could not find `"items": qs,` anywhere in views.py')
    s2 = s.replace('"items": qs,', '"items": qs,\n        "show": show,', 1)
else:
    s2 = s.replace('"items": qs,', '"items": qs,\n        "show": show,', 1)

p.write_text(s2)
print("OK: added show to template context")
