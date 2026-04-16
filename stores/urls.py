from django.urls import path
from . import views

app_name = "stores"

urlpatterns = [
    path("", views.index, name="index"),
    path("request/create/", views.request_create, name="request_create"),
    path("request/<int:pk>/", views.request_review, name="request_review"),
    path("request/<int:pk>/submit/", views.submit_request, name="submit_request"),
    path("request/<int:pk>/approve/", views.approve_request, name="approve_request"),
    path("request/<int:pk>/reject/", views.reject_request, name="reject_request"),
    path("items/create/", views.item_create, name="item_create"),
    path("request/<int:pk>/ready/", views.ready_for_pickup, name="ready_for_pickup"),
    path("request/<int:pk>/collect/", views.confirm_collection, name="confirm_collection"),
    path("inventory/", views.inventory_view, name="inventory"),
    path("restock/create/", views.restock_create, name="restock_create"),
    path("restock/<int:pk>/", views.restock_review, name="restock_review"),
    path("restock/<int:pk>/approve/", views.restock_approve, name="restock_approve"),
    path("restock/<int:pk>/reject/", views.restock_reject, name="restock_reject"),
    path("restock/<int:pk>/finalize/", views.restock_finalize, name="restock_finalize"),
]
