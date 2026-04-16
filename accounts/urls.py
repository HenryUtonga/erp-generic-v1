from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.index, name="index"),
    path("batch/<int:batch_id>/", views.batch_detail, name="batch_detail"),
    path("batch/<int:batch_id>/export/", views.export_batch, name="export_batch"),
    path("prepared-payment/<int:line_id>/split/", views.split_payment, name="split_payment"),
    path("attendance/<int:review_id>/", views.attendance_review_detail, name="attendance_review_detail"),
    path("suppliers/", views.supplier_list, name="supplier_list"),
    path("suppliers/add/", views.add_supplier, name="add_supplier"),
    path("suppliers/<int:supplier_id>/update/", views.update_supplier, name="update_supplier"),
    path("suppliers/<int:supplier_id>/delete/", views.delete_supplier, name="delete_supplier"),
]
