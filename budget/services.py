from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from .models import BudgetLine, BudgetTransaction, WorkflowBudgetAllocation


def money(value):
    return Decimal(value or 0)


def get_budget_line_balance(budget_line: BudgetLine) -> dict:
    committed = budget_line.workflow_allocations.filter(
        status__in=["PLANNED", "COMMITTED"]
    ).aggregate(total=Sum("amount"))["total"]

    spent = budget_line.workflow_allocations.filter(
        status="SPENT"
    ).aggregate(total=Sum("amount"))["total"]

    allocated = budget_line.allocated_amount

    return {
        "allocated": money(allocated),
        "committed": money(committed),
        "spent": money(spent),
        "available": money(allocated) - money(committed) - money(spent),
    }


def can_allocate_amount(budget_line: BudgetLine, amount) -> bool:
    balance = get_budget_line_balance(budget_line)
    return balance["available"] >= money(amount)


@transaction.atomic
def create_workflow_allocation(workflow_type: str, workflow_reference_id: str, allocations: list, note: str = ""):
    created = []

    for item in allocations:
        budget_line = BudgetLine.objects.select_for_update().get(id=item["budget_line_id"])
        amount = money(item["amount"])

        if amount <= 0:
            raise ValueError(f"Allocation amount must be greater than zero for budget line {budget_line.id}")

        if not can_allocate_amount(budget_line, amount):
            balance = get_budget_line_balance(budget_line)
            raise ValueError(
                f"Insufficient budget on '{budget_line.item_name}'. "
                f"Available={balance['available']}, Requested={amount}"
            )

        alloc = WorkflowBudgetAllocation.objects.create(
            workflow_type=workflow_type,
            workflow_reference_id=workflow_reference_id,
            budget_line=budget_line,
            amount=amount,
            status="PLANNED",
            note=note,
        )
        created.append(alloc)

    return created


@transaction.atomic
def commit_workflow_allocations(workflow_type: str, workflow_reference_id: str):
    allocations = WorkflowBudgetAllocation.objects.select_for_update().filter(
        workflow_type=workflow_type,
        workflow_reference_id=workflow_reference_id,
        status="PLANNED",
    )

    for alloc in allocations:
        alloc.status = "COMMITTED"
        alloc.save(update_fields=["status", "updated_at"])

        BudgetTransaction.objects.create(
            budget_line=alloc.budget_line,
            transaction_type="COMMITMENT",
            workflow_type=workflow_type,
            reference=workflow_reference_id,
            workflow_reference_id=workflow_reference_id,
            description=f"Committed from {workflow_type} {workflow_reference_id}",
            amount=alloc.amount,
        )

    return allocations.count()


@transaction.atomic
def spend_workflow_allocations(workflow_type: str, workflow_reference_id: str):
    allocations = WorkflowBudgetAllocation.objects.select_for_update().filter(
        workflow_type=workflow_type,
        workflow_reference_id=workflow_reference_id,
        status__in=["PLANNED", "COMMITTED"],
    )

    for alloc in allocations:
        alloc.status = "SPENT"
        alloc.save(update_fields=["status", "updated_at"])

        budget_line = alloc.budget_line
        budget_line.spent_amount = money(budget_line.spent_amount) + money(alloc.amount)
        budget_line.save(update_fields=["spent_amount", "updated_at"])

        BudgetTransaction.objects.create(
            budget_line=budget_line,
            transaction_type="EXPENDITURE",
            workflow_type=workflow_type,
            reference=workflow_reference_id,
            workflow_reference_id=workflow_reference_id,
            description=f"Spent from {workflow_type} {workflow_reference_id}",
            amount=alloc.amount,
        )

    return allocations.count()


@transaction.atomic
def reverse_workflow_allocations(workflow_type: str, workflow_reference_id: str, note: str = ""):
    allocations = WorkflowBudgetAllocation.objects.select_for_update().filter(
        workflow_type=workflow_type,
        workflow_reference_id=workflow_reference_id,
        status__in=["PLANNED", "COMMITTED"],
    )

    for alloc in allocations:
        alloc.status = "REVERSED"
        alloc.note = f"{alloc.note}\n{note}".strip()
        alloc.save(update_fields=["status", "note", "updated_at"])

        BudgetTransaction.objects.create(
            budget_line=alloc.budget_line,
            transaction_type="REVERSAL",
            workflow_type=workflow_type,
            reference=workflow_reference_id,
            workflow_reference_id=workflow_reference_id,
            description=f"Reversed allocation from {workflow_type} {workflow_reference_id}",
            amount=alloc.amount,
        )

    return allocations.count()
