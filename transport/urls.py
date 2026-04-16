from django.urls import path
from . import views

app_name = "transport"

urlpatterns = [
    path("", views.home, name="home"),
    path("vehicles/", views.vehicles, name="vehicles"),
    path("vehicles/<int:vehicle_id>/toggle-active/", views.vehicle_toggle_active, name="vehicle_toggle_active"),
    path("profiles/", views.profiles, name="profiles"),
    path("profiles/<int:profile_id>/edit/", views.profile_edit, name="profile_edit"),
    path("employee-profiles/<int:user_id>/edit/", views.employee_profile_edit, name="employee_profile_edit"),
    path("drivers/", views.drivers, name="drivers"),
    path("drivers/create/", views.driver_create, name="driver_create"),
    path("destinations/", views.destinations, name="destinations"),
    path("defaults/", views.defaults, name="defaults"),
    path("employee-profiles/", views.employee_profiles, name="employee_profiles"),
    path("drivers/<int:driver_id>/edit/", views.driver_edit, name="driver_edit"),
    path("vehicles/<int:vehicle_id>/edit/", views.vehicle_edit, name="vehicle_edit"),
]
