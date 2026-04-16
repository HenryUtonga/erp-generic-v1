from django.urls import path
from . import views

app_name = "admin_assist"

urlpatterns = [
    path("", views.index, name="index"),

    path("hotels/", views.hotel_list, name="hotel_list"),
    path("hotels/create/", views.hotel_create, name="hotel_create"),
    path("hotels/<int:hotel_id>/update/", views.hotel_update, name="hotel_update"),
    path("hotels/<int:hotel_id>/toggle/", views.hotel_toggle_active, name="hotel_toggle_active"),
    path("attendance/", views.attendance_register_list, name="attendance_register_list"),
    path("attendance/<int:register_id>/", views.attendance_register_detail, name="attendance_register_detail"),
    path("employee-preferences/", views.employee_preferences, name="employee_preferences"),
    path("employee-preferences/<int:preference_id>/update/", views.employee_preferences_update, name="employee_preferences_update"),
    path("attendance/external-attendee-lookup/", views.external_attendee_lookup, name="external_attendee_lookup"),
]
