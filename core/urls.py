from django.urls import path
from . import views

app_name = "core"

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("internal/er-price-build-up/", views.er_price_build_up, name="er_price_build_up"),

    # Audit mode controls
    path("enter-audit-mode/", views.enter_audit_mode, name="enter_audit_mode"),
    path("exit-audit-mode/", views.exit_audit_mode, name="exit_audit_mode"),
    path("actions/", views.action_center, name="action_center"),
]
