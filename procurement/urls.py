from django.urls import path
from . import views

app_name = "procurement"

urlpatterns = [
    path("", views.index, name="index"),
    path("create-batch/", views.create_batch, name="create_batch"),
    path("batch/<int:batch_id>/", views.batch_detail, name="batch_detail"),
    path("batch/<int:batch_id>/mark-processed/", views.mark_processed, name="mark_processed"),
]
