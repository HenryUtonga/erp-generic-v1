from pathlib import Path

path = Path("/opt/workflow/django/travel/urls.py")
text = path.read_text()

old = '''urlpatterns = [

    # list of travel requests
    path("", views.travel_list, name="list"),

    # create travel request
    path("new/", views.travel_create, name="create"),

    # detail page
    path("<int:travel_id>/", views.travel_detail, name="detail"),

]
'''

new = '''urlpatterns = [

    # list of travel requests
    path("", views.travel_list, name="list"),

    # create travel request
    path("new/", views.travel_create, name="create"),

    # detail / edit / workflow action
    path("<int:travel_id>/", views.travel_detail, name="detail"),
    path("<int:travel_id>/edit/", views.travel_edit, name="edit"),
    path("<int:travel_id>/action/", views.travel_workflow_action, name="workflow_action"),

]
'''

if old not in text:
    raise SystemExit("Target urlpatterns block not found.")

path.write_text(text.replace(old, new, 1))
print(f"Patched: {path}")
