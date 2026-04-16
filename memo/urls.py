from django.urls import path
from . import views

app_name = "memo"

urlpatterns = [
    path("", views.memo_list, name="home"),
    path("new/", views.memo_create, name="create"),
    path("<int:memo_id>/", views.memo_detail, name="detail"),
    path("<int:memo_id>/edit/", views.memo_edit, name="edit"),

    path("<int:memo_id>/action/", views.memo_workflow_action, name="workflow_action"),
    path("api/filing-children/", views.filing_children, name="filing_children"),
    path("api/dspace-search/", views.dspace_search_api, name="dspace_search"),
    path("api/expense-items/", views.memo_expense_items_api, name="expense_items_api"),
    path("api/check-budget/", views.memo_check_budget_api, name="check_budget"),
]
