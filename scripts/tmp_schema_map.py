from django.apps import apps

def field_type(f):
    # best-effort readable type string
    t = f.get_internal_type() if hasattr(f, "get_internal_type") else type(f).__name__
    return t

out_lines = []
out_lines.append("MERA MIS - DJANGO MODEL FIELD MAP\n")

for model in sorted(apps.get_models(), key=lambda m: (m._meta.app_label, m.__name__)):
    app_label = model._meta.app_label
    name = model.__name__
    db_table = model._meta.db_table
    out_lines.append(f"\n[{app_label}.{name}]  table={db_table}")

    # local concrete fields only (actual DB columns)
    for f in model._meta.local_fields:
        col = getattr(f, "column", None)
        null = getattr(f, "null", None)
        blank = getattr(f, "blank", None)
        unique = getattr(f, "unique", None)
        primary = getattr(f, "primary_key", None)
        rel = ""
        if getattr(f, "is_relation", False) and getattr(f, "remote_field", None):
            rel = f" -> {f.remote_field.model._meta.label}"

        out_lines.append(
            f"  - {f.name:28} col={col!s:18} type={field_type(f):16} "
            f"null={null} blank={blank} unique={unique} pk={primary}{rel}"
        )

open("/app/schema_map.txt", "w").write("\n".join(out_lines))
print("WROTE: /app/schema_map.txt")
