from pathlib import Path

path = Path("/opt/workflow/django/er_pricing/views.py")
text = path.read_text()

old = """            obj = existing.get(key)
            if obj is None:
                RouteNegotiatedValue.objects.create(
                    negotiation_set=ns, route=route, key=key, value=val
                )
            else:
                obj.value = val
                obj.save(update_fields=["value"])
"""

new = """            RouteNegotiatedValue.objects.update_or_create(
                negotiation_set=ns,
                route=route,
                key=key,
                defaults={"value": val},
            )
"""

if old not in text:
    raise SystemExit("Target save block not found exactly. No changes made.")

text = text.replace(old, new, 1)
path.write_text(text)

print("Patched:", path)
