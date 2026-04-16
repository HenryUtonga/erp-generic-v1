from pathlib import Path

target = Path("/opt/workflow/django/travel/urls.py")

content = '''from django.urls import path
from . import views

app_name = "travel"

urlpatterns = [
    path("new/", views.travel_create, name="create"),
    path("<int:travel_id>/", views.travel_detail, name="detail"),
]
'''

target.write_text(content)
print(f"Wrote: {target}")
