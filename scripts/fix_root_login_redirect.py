from pathlib import Path

path = Path("/opt/workflow/django/config/urls.py")
text = path.read_text()

old_import = "from django.urls import path, include\n"
new_import = "from django.urls import path, include\nfrom django.views.generic import RedirectView\n"

if "from django.views.generic import RedirectView" not in text:
    if old_import not in text:
        raise SystemExit("Could not find django.urls import line.")
    text = text.replace(old_import, new_import, 1)

old_block = """urlpatterns = [
    path("admin/", admin.site.urls),
"""

new_block = """urlpatterns = [
    path("", RedirectView.as_view(pattern_name="login", permanent=False)),
    path("admin/", admin.site.urls),
"""

if 'path("", RedirectView.as_view(pattern_name="login", permanent=False)),' not in text:
    if old_block not in text:
        raise SystemExit("Could not find urlpatterns start block.")
    text = text.replace(old_block, new_block, 1)

path.write_text(text)
print("Patched:", path)
