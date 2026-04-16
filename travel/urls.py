from django.urls import path
from . import views

app_name = "travel"

urlpatterns = [

    # list of travel requests
    path("", views.travel_list, name="list"),

    # create travel request
    path("new/", views.travel_create, name="create"),

    # detail / edit / workflow action
    path("<int:travel_id>/", views.travel_detail, name="detail"),
    path("<int:travel_id>/edit/", views.travel_edit, name="edit"),
    path("<int:travel_id>/action/", views.travel_workflow_action, name="workflow_action"),

]
