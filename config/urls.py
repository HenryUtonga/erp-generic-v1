from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="login", permanent=False)),
    path("admin/", admin.site.urls),

    # ER Pricing module
    path("er-pricing/", include(("er_pricing.urls", "er_pricing"), namespace="er_pricing")),


    # Built-in auth views: /login/ /logout/ /password_change/ etc.
    path("", include("django.contrib.auth.urls")),

    # Core app routes: /dashboard/
    path("", include(("core.urls", "core"), namespace="core")),

    # memo module
    path("memo/", include("memo.urls")),

    # Budget module

    path("budget/", include(("budget.urls", "budget"), namespace="budget")),

    # Travel module
    path("travel/", include(("travel.urls", "travel"), namespace="travel")),

    # Fleet Management module
    path("transport/", include(("transport.urls", "transport"), namespace="transport")),

    # Admin Assistant module
    path("admin-assist/", include("admin_assist.urls")),
    # Accounts module
    path("accounts/", include(("accounts.urls", "accounts"), namespace="accounts")),

    # Procurement module
    path("procurement/", include(("procurement.urls", "procurement"), namespace="procurement")),

    # Loan module
    path("loan/", include(("loan.urls", "loan"), namespace="loan")),

    # stores module
    path("stores/", include(("stores.urls", "stores"), namespace="stores")),

]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
