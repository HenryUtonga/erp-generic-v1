from pathlib import Path

views_path = Path("/opt/workflow/django/memo/views.py")
list_tpl_path = Path("/opt/workflow/django/memo/templates/memo/list.html")

views_text = views_path.read_text()
list_text = list_tpl_path.read_text()

old_views = """    if memo.status == "AMENDMENTS_REQUESTED":
        allowed_editor_id = memo.creator_id
        if memo.current_holder_id and memo.current_holder_id != memo.creator_id:
            allowed_editor_id = memo.current_holder_id

        if request.user.id == allowed_editor_id:
            return redirect("memo:edit", memo_id=memo.id)
"""

new_views = """    if memo.status == "DRAFT" and memo.creator_id == request.user.id:
        return redirect("memo:edit", memo_id=memo.id)

    if memo.status == "AMENDMENTS_REQUESTED":
        allowed_editor_id = memo.creator_id
        if memo.current_holder_id and memo.current_holder_id != memo.creator_id:
            allowed_editor_id = memo.current_holder_id

        if request.user.id == allowed_editor_id:
            return redirect("memo:edit", memo_id=memo.id)
"""

if old_views not in views_text:
    raise SystemExit("memo_detail block not found in views.py")

views_text = views_text.replace(old_views, new_views, 1)

old_link = """{% if memo.status == 'AMENDMENTS_REQUESTED' and memo.current_holder_id == request.user.id %}{% url 'memo:edit' memo.id %}{% elif memo.status == 'AMENDMENTS_REQUESTED' and memo.creator_id == request.user.id %}{% url 'memo:edit' memo.id %}{% else %}{% url 'memo:detail' memo.id %}{% endif %}"""

new_link = """{% if memo.status == 'DRAFT' and memo.creator_id == request.user.id %}{% url 'memo:edit' memo.id %}{% elif memo.status == 'AMENDMENTS_REQUESTED' and memo.current_holder_id == request.user.id %}{% url 'memo:edit' memo.id %}{% elif memo.status == 'AMENDMENTS_REQUESTED' and memo.creator_id == request.user.id %}{% url 'memo:edit' memo.id %}{% else %}{% url 'memo:detail' memo.id %}{% endif %}"""

if old_link not in list_text:
    raise SystemExit("Target memo link block not found in list.html")

list_text = list_text.replace(old_link, new_link)

views_path.write_text(views_text)
list_tpl_path.write_text(list_text)

print(f"Patched: {views_path}")
print(f"Patched: {list_tpl_path}")
