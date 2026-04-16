from django.urls import path
from . import views

app_name = "er_pricing"

urlpatterns = [
    path("system-admin/", views.system_admin_home, name="system_admin_home"),
    path("system-admin/run-globals/", views.run_globals, name="run_globals"),
    path("system-admin/negotiations/", views.negotiation_set_list, name="negotiation_set_list"),
    path("system-admin/routes/", views.system_admin_routes, name="system_admin_routes"),
    path("system-admin/routes/<int:route_id>/terms/", views.route_terms_edit, name="route_terms_edit"),
    path("runs/<int:run_id>/change-status/", views.run_change_status, name="run_change_status"),
    path("", views.home, name="home"),

    # Runs
    path("runs/", views.run_list, name="run_list"),
    path("runs/new/", views.run_create, name="run_create"),
    path("runs/<int:run_id>/", views.run_detail, name="run_detail"),

    # Inputs per fuel (route-level inputs)
    path("runs/<int:run_id>/inputs/<str:fuel_code>/", views.inputs_edit, name="inputs_edit"),

    # BuildUp inputs (AC19..AC27, AC36, AC38..AC40, AC42) for all fuels
    path("runs/<int:run_id>/buildup-inputs/", views.buildup_inputs_all, name="buildup_inputs_all"),

    # Build run
    path("runs/<int:run_id>/build/", views.run_build, name="run_build"),

    # Exports to PDF
    path("runs/<int:run_id>/export/", views.run_export_pdf, name="run_export_pdf"),
    path("runs/<int:run_id>/export-pdf/", views.run_export_pdf, name="run_export_pdf"),

    # Display the final build up
    path("runs/<int:run_id>/price-buildup/", views.price_buildup, name="price_buildup"),


    path("runs/<int:run_id>/board-approved/", views.run_board_approved, name="run_board_approved"),
]
