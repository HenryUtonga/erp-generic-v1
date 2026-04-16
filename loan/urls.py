from django.urls import path
from . import views

app_name = "loan"

urlpatterns = [
    path("", views.loan_home, name="home"),
    path("apply/", views.loan_apply, name="apply"),
    path("review/<int:loan_id>/", views.loan_review, name="review"),
]
