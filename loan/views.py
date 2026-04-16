from decimal import Decimal
from loan.payroll_import import get_latest_salary_by_employee_code
from loan.payslip_import import read_latest_payslip
from django.contrib.auth.models import Group
from django.db import models
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404
from django.contrib.auth import authenticate

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from core.services.email_builder import build_workflow_email

from loan.forms import LoanApplicationForm
from memo.models import FilingIndex
from loan.models import LoanAction, LoanApplication
from loan.services import LoanEligibilityService
from loan.services.loan_numbering import build_loan_reference
from accounts.models import AccountsPreparedPaymentLine
from transport.models import TransportEmployeeProfile

import logging
from core.models import EmailQueue
from django.urls import reverse
from django.contrib.auth.models import Group

notify_logger = logging.getLogger(__name__)


def _loan_user_email(user):
    return (getattr(user, "email", "") or "").strip()


def _safe_send_loan_email(subject: str, body: str, recipients: list[str]) -> None:
    recipients = sorted(set([(r or "").strip() for r in recipients if (r or "").strip()]))
    if not recipients:
        return
    try:
        EmailQueue.objects.create(
            subject=subject,
            body=body,
            recipients=",".join(recipients),
            status="PENDING",
        )
    except Exception:
        notify_logger.exception("Failed to queue loan workflow email: %s", subject)


def _loan_link(request, loan):
    return request.build_absolute_uri(reverse("loan:review", args=[loan.id]))


def _get_group_users(group_name):
    group = Group.objects.filter(name=group_name).first()
    if not group:
        return []
    return list(group.user_set.filter(is_active=True))

def _notify_hr_on_submission(request, loan):
    recipients = [_loan_user_email(u) for u in _get_group_users("HR_LOAN")]

    subject, body = build_workflow_email(
        workflow_type="Loan",
        reference=loan.reference,
        action_label="Submitted",
        recipient_name="HR Officer",
        subject_text=loan.loan_type.name,
        status_text=loan.status,
        required_action="Review the loan application and take the next workflow action.",
        link=_loan_link(request, loan),
        extra_lines=[
            f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}",
            f"Loan Type: {loan.loan_type.name}",
            f"Amount: {loan.requested_amount}",
        ],
    )

    _safe_send_loan_email(subject, body, recipients)

def _notify_hr_after_accounts_forward(request, loan):
    recipients = [_loan_user_email(u) for u in _get_group_users("HR_LOAN")]
    subject = f"Loan forwarded to HR for review: {loan.reference}"
    body = (
        f"Accounts has reviewed and forwarded a loan to HR.\n\n"
        f"Reference: {loan.reference}\n"
        f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}\n"
        f"Loan Type: {loan.loan_type.name}\n"
        f"Amount: {loan.requested_amount}\n\n"
        f"Please click the link below to review and action it:\n"
        f"{_loan_link(request, loan)}"
    )
    _safe_send_loan_email(subject, body, recipients)


def _notify_creator_loan_rejected(request, loan, rejected_by_label):
    recipients = [_loan_user_email(loan.applicant)]
    subject = f"Loan rejected: {loan.reference}"
    body = (
        f"Your loan application has been rejected by {rejected_by_label}.\n\n"
        f"Reference: {loan.reference}\n"
        f"Loan Type: {loan.loan_type.name}\n"
        f"Amount: {loan.requested_amount}\n\n"
        f"You can review the loan using the link below:\n"
        f"{_loan_link(request, loan)}"
    )
    _safe_send_loan_email(subject, body, recipients)

def _notify_creator_and_committee_after_hr_approval(request, loan):
    creator_subject, creator_body = build_workflow_email(
        workflow_type="Loan",
        reference=loan.reference,
        action_label="Endorsed by HR",
        recipient_name=loan.applicant.get_full_name() or loan.applicant.username,
        subject_text=loan.loan_type.name,
        status_text=loan.status,
        required_action="No action is required from you at this stage. The loan has been forwarded to the Loan Committee.",
        link=_loan_link(request, loan),
        extra_lines=[
            f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}",
            f"Loan Type: {loan.loan_type.name}",
            f"Amount: {loan.requested_amount}",
        ],
    )

    committee_subject, committee_body = build_workflow_email(
        workflow_type="Loan",
        reference=loan.reference,
        action_label="Awaiting Committee Review",
        recipient_name="Loan Committee Member",
        subject_text=loan.loan_type.name,
        status_text=loan.status,
        required_action="Review the loan application and take the next workflow action.",
        link=_loan_link(request, loan),
        extra_lines=[
            f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}",
            f"Loan Type: {loan.loan_type.name}",
            f"Amount: {loan.requested_amount}",
        ],
    )

    items = [
        {
            "subject": creator_subject,
            "body": creator_body,
            "recipients": [_loan_user_email(loan.applicant)],
        }
    ]

    committee_recipients = [_loan_user_email(u) for u in _get_group_users("LOAN_COMMITTEE")]
    if committee_recipients:
        items.append(
            {
                "subject": committee_subject,
                "body": committee_body,
                "recipients": committee_recipients,
            }
        )

    for item in items:
        _safe_send_loan_email(item["subject"], item["body"], item["recipients"])

def _notify_chair_quorum_reached(request, loan):
    recipients = [_loan_user_email(u) for u in _get_group_users("LOAN_COMMITTEE_CHAIR")]
    subject = f"Loan ready for Chair review: {loan.reference}"
    body = (
        f"The required Loan Committee endorsements have been reached.\n\n"
        f"Reference: {loan.reference}\n"
        f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}\n"
        f"Loan Type: {loan.loan_type.name}\n"
        f"Amount: {loan.requested_amount}\n\n"
        f"Please click the link below to review and action it:\n"
        f"{_loan_link(request, loan)}"
    )
    _safe_send_loan_email(subject, body, recipients)

def _notify_creator_and_director_after_chair_approval(request, loan):
    creator_subject, creator_body = build_workflow_email(
        workflow_type="Loan",
        reference=loan.reference,
        action_label="Endorsed by Chair",
        recipient_name=loan.applicant.get_full_name() or loan.applicant.username,
        subject_text=loan.loan_type.name,
        status_text=loan.status,
        required_action="No action is required from you at this stage. The loan has been forwarded to the Director of Finance.",
        link=_loan_link(request, loan),
        extra_lines=[
            f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}",
            f"Loan Type: {loan.loan_type.name}",
            f"Amount: {loan.requested_amount}",
        ],
    )

    director_subject, director_body = build_workflow_email(
        workflow_type="Loan",
        reference=loan.reference,
        action_label="Awaiting Director Review",
        recipient_name="Director of Finance",
        subject_text=loan.loan_type.name,
        status_text=loan.status,
        required_action="Review the loan application and take the next workflow action.",
        link=_loan_link(request, loan),
        extra_lines=[
            f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}",
            f"Loan Type: {loan.loan_type.name}",
            f"Amount: {loan.requested_amount}",
        ],
    )

    items = [
        {
            "subject": creator_subject,
            "body": creator_body,
            "recipients": [_loan_user_email(loan.applicant)],
        }
    ]

    director_recipients = [_loan_user_email(u) for u in _get_group_users("DIRECTOR_FINANCE")]
    if director_recipients:
        items.append(
            {
                "subject": director_subject,
                "body": director_body,
                "recipients": director_recipients,
            }
        )

    for item in items:
        _safe_send_loan_email(item["subject"], item["body"], item["recipients"])

def _notify_creator_and_ceo_after_director_approval(request, loan):
    creator_subject, creator_body = build_workflow_email(
        workflow_type="Loan",
        reference=loan.reference,
        action_label="Endorsed by Director of Finance",
        recipient_name=loan.applicant.get_full_name() or loan.applicant.username,
        subject_text=loan.loan_type.name,
        status_text=loan.status,
        required_action="No action is required from you at this stage. The loan has been forwarded to the CEO for approval.",
        link=_loan_link(request, loan),
        extra_lines=[
            f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}",
            f"Loan Type: {loan.loan_type.name}",
            f"Amount: {loan.requested_amount}",
        ],
    )

    ceo_subject, ceo_body = build_workflow_email(
        workflow_type="Loan",
        reference=loan.reference,
        action_label="Awaiting CEO Approval",
        recipient_name="CEO",
        subject_text=loan.loan_type.name,
        status_text=loan.status,
        required_action="Review and approve the loan application.",
        link=_loan_link(request, loan),
        extra_lines=[
            f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}",
            f"Loan Type: {loan.loan_type.name}",
            f"Amount: {loan.requested_amount}",
        ],
    )

    items = [
        {
            "subject": creator_subject,
            "body": creator_body,
            "recipients": [_loan_user_email(loan.applicant)],
        }
    ]

    ceo_recipients = [_loan_user_email(u) for u in _get_group_users("CEO")]
    if ceo_recipients:
        items.append(
            {
                "subject": ceo_subject,
                "body": ceo_body,
                "recipients": ceo_recipients,
            }
        )

    for item in items:
        _safe_send_loan_email(item["subject"], item["body"], item["recipients"])

def _notify_creator_and_accounts_after_ceo_approval(request, loan):
    creator_subject, creator_body = build_workflow_email(
        workflow_type="Loan",
        reference=loan.reference,
        action_label="Approved by CEO",
        recipient_name=loan.applicant.get_full_name() or loan.applicant.username,
        subject_text=loan.loan_type.name,
        status_text=loan.status,
        required_action="Review the approved loan and await payment processing.",
        link=_loan_link(request, loan),
        extra_lines=[
            f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}",
            f"Loan Type: {loan.loan_type.name}",
            f"Amount: {loan.requested_amount}",
        ],
        approved=True,
    )

    accounts_subject, accounts_body = build_workflow_email(
        workflow_type="Loan",
        reference=loan.reference,
        action_label="Awaiting Accounts Processing",
        recipient_name="Accounts Officer",
        subject_text=loan.loan_type.name,
        status_text=loan.status,
        required_action="Prepare and process the approved loan for payment.",
        link=_loan_link(request, loan),
        extra_lines=[
            f"Applicant: {loan.applicant.get_full_name() or loan.applicant.username}",
            f"Loan Type: {loan.loan_type.name}",
            f"Amount: {loan.requested_amount}",
        ],
        approved=True,
    )

    items = [
        {
            "subject": creator_subject,
            "body": creator_body,
            "recipients": [_loan_user_email(loan.applicant)],
        }
    ]

    accounts_recipients = [_loan_user_email(u) for u in _get_group_users("ACCOUNTS")]
    if accounts_recipients:
        items.append(
            {
                "subject": accounts_subject,
                "body": accounts_body,
                "recipients": accounts_recipients,
            }
        )

    for item in items:
        _safe_send_loan_email(item["subject"], item["body"], item["recipients"])

@login_required
def loan_home(request):
    user_groups = request.user.groups.all()
    action_group_names = [
        "HR_LOAN",
        "LOAN_COMMITTEE",
        "LOAN_COMMITTEE_CHAIR",
        "DIRECTOR_FINANCE",
        "CEO",
    ]

    can_action_loans = request.user.groups.filter(
        name__in=action_group_names
    ).exists()

    my_loans = LoanApplication.objects.filter(
        applicant=request.user
    ).select_related(
        "loan_type",
        "current_holder",
        "current_group",
    ).order_by("-created_at")

    needs_action = LoanApplication.objects.none()
    actioned = LoanApplication.objects.none()

    if can_action_loans:
        actioned_ids = LoanAction.objects.filter(
            action_by=request.user
        ).values_list("loan_application_id", flat=True)

        needs_action = LoanApplication.objects.filter(
            models.Q(current_holder=request.user) |
            models.Q(current_group__in=user_groups)
        ).exclude(
            applicant=request.user
        ).exclude(
            id__in=actioned_ids
        ).select_related(
            "loan_type",
            "applicant",
            "current_holder",
            "current_group",
        ).distinct().order_by("-created_at")

        actioned = LoanApplication.objects.filter(
            id__in=actioned_ids
        ).exclude(
            applicant=request.user
        ).select_related(
            "loan_type",
            "applicant",
            "current_holder",
            "current_group",
        ).distinct().order_by("-updated_at", "-created_at")

    return render(
        request,
        "loan/index.html",
        {
            "my_loans": my_loans,
            "needs_action": needs_action,
            "actioned": actioned,
            "can_action_loans": can_action_loans,
        },
    )

@login_required
def loan_apply(request):
    # Get HR profile using name
    full_name = request.user.get_full_name() or request.user.username
    parts = full_name.strip().split()

    first_name = parts[0] if parts else ""
    last_name = parts[-1] if len(parts) > 1 else ""

    from loan.hr_import import get_hr_profile_by_name
    hr_data = get_hr_profile_by_name(first_name, last_name)

    employee_code = hr_data["employee_code"] if hr_data else None

    salary_data = get_latest_salary_by_employee_code(employee_code) if employee_code else None
    payslip_data = read_latest_payslip(employee_code, hr_data["birth_date"].strftime("%Y%m%d")) if employee_code and hr_data and hr_data.get("birth_date") else None

    initial = {
        "applicant_full_name": full_name,
        "position": hr_data["position"] if hr_data else "",
        "first_appointment_date": hr_data["first_appointment_date"] if hr_data else None,
        "terms_of_appointment": "" if not hr_data or hr_data["terms_of_appointment"] == "NULL" else hr_data["terms_of_appointment"],
        "age": hr_data["age"] if hr_data else "",
        "gross_salary": payslip_data["gross_salary"] if payslip_data and payslip_data.get("gross_salary") else "0.00",
        "present_salary": str(salary_data["amount"]) if salary_data else "0.00",
    }
    if request.method == "POST":
        form = LoanApplicationForm(request.POST)
        if form.is_valid():
            loan = form.save(commit=False)
            loan.applicant = request.user

            domain_password = (request.POST.get("domain_password") or "").strip()

            if not domain_password:
                form.add_error(None, "Please enter your domain password to submit.")
                return render(
                    request,
                    "loan/apply.html",
                    {
                        "form": form,
                    },
                )

            auth_user = authenticate(
                request,
                username=request.user.username,
                password=domain_password,
            )

            if not auth_user:
                form.add_error(None, "Domain password is incorrect.")
                return render(
                    request,
                    "loan/apply.html",
                    {
                        "form": form,
                    },
                )

            # Get latest payroll net salary using employee code
            employee_code = hr_data["employee_code"] if hr_data else None

            salary_data = get_latest_salary_by_employee_code(employee_code) if employee_code else None
            payslip_data = read_latest_payslip(
                employee_code,
                hr_data["birth_date"].strftime("%Y%m%d")
            ) if employee_code and hr_data and hr_data.get("birth_date") else None

            if salary_data:
                loan.present_salary = Decimal(str(salary_data["amount"]))
                net_salary = Decimal(str(salary_data["amount"]))
            else:
                loan.present_salary = Decimal("0.00")
                net_salary = Decimal("0.00")

            if payslip_data and payslip_data.get("gross_salary"):
                loan.gross_salary = Decimal(str(payslip_data["gross_salary"]))
                gross_salary = Decimal(str(payslip_data["gross_salary"]))
            else:
                loan.gross_salary = Decimal("0.00")
                gross_salary = Decimal("0.00")
            # Keep visible snapshot fields on the application
            loan.applicant_full_name = request.user.get_full_name() or request.user.username

            # Temporary placeholders until Sage HR integration is wired
            if not loan.position:
                loan.position = ""
            if not loan.terms_of_appointment:
                loan.terms_of_appointment = ""
            if loan.age in [None, ""]:
                loan.age = None

            service = LoanEligibilityService(
                gross_salary=gross_salary,
                net_salary=net_salary,
            )

            result = service.validate(
                applicant=request.user,
                loan_type=loan.loan_type,
                requested_amount=loan.requested_amount,
                repayment_months=loan.repayment_months,
            )

            loan.gross_salary = result["gross_salary"]
            loan.net_salary = result["net_salary"]
            loan.present_salary = result["net_salary"]
            loan.interest_rate = loan.loan_type.interest_rate
            loan.monthly_repayment = result["monthly_repayment"]

            if not result["ok"]:
                for error in result["errors"]:
                    form.add_error(None, error)
            else:
                hr_group = Group.objects.filter(name="HR_LOAN").first()

                filing_map = {
                    "GENERAL": "MERA/ADMIN/14/3/5",
                    "CAR": "MERA/ADMIN/14/3/2",
                    "EDUCATION": "MERA/ADMIN/14/3/4",
                    "EMERGENCY": "MERA/ADMIN/14/3/3",
                    "HOUSE": "MERA/ADMIN/14/3/1",
                    "MOTORCYCLE": "MERA/ADMIN/14/3/9",
                    "BICYCLE": "MERA/ADMIN/14/3/6",
                }

                filing_path = filing_map.get(loan.loan_type.code)
                filing_index = FilingIndex.objects.filter(full_path=filing_path).first() if filing_path else None

                if not filing_index:
                    form.add_error(None, "Loan filing index could not be determined.")
                    return render(
                        request,
                        "loan/apply.html",
                        {
                            "form": form,
                        },
                    )

                reference, loan_number = build_loan_reference(filing_index)

                loan.filing_index = filing_index
                loan.reference = reference
                loan.loan_number = loan_number
                loan.status = "SUBMITTED"
                loan.current_holder = None
                loan.current_group = hr_group
                loan.save()

                LoanAction.objects.create(
                    loan_application=loan,
                    action_by=request.user,
                    action="SUBMIT",
                    comment="Loan application submitted."
                )
                _notify_hr_on_submission(request, loan)

                messages.success(request, "Loan application submitted successfully.")
                return redirect("loan:home")
    else:
        form = LoanApplicationForm(initial=initial)

    return render(
        request,
        "loan/apply.html",
        {
            "form": form,
        },
    )

@login_required
def loan_review(request, loan_id):
    loan = get_object_or_404(
        LoanApplication.objects.select_related(
            "loan_type",
            "applicant",
            "current_holder",
            "current_group",
        ),
        pk=loan_id,
    )

    user_groups = request.user.groups.all()

    is_creator = loan.applicant == request.user
    is_current_holder = loan.current_holder == request.user if loan.current_holder else False
    is_in_group = loan.current_group in user_groups if loan.current_group else False

    allowed = (
        is_creator or
        is_current_holder or
        is_in_group
    )

    if not allowed:
        return HttpResponseForbidden("You do not have permission to review this loan.")

    is_hr_reviewer = request.user.groups.filter(name="HR_LOAN").exists()
    is_committee_member = request.user.groups.filter(name="LOAN_COMMITTEE").exists()
    is_committee_chair = request.user.groups.filter(name="LOAN_COMMITTEE_CHAIR").exists()
    is_director_finance = request.user.groups.filter(name="DIRECTOR_FINANCE").exists()
    is_ceo = request.user.groups.filter(name="CEO").exists()

    actions = LoanAction.objects.filter(
        loan_application=loan
    ).select_related("action_by").order_by("-created_at")

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()
        comment = (request.POST.get("comment") or "").strip()
        domain_password = (request.POST.get("domain_password") or "").strip()

        hr_check_personal_file = request.POST.get("hr_check_personal_file") == "on"
        hr_check_conditions_of_service = request.POST.get("hr_check_conditions_of_service") == "on"

        if not domain_password:
            messages.error(request, "Please enter your domain password to complete this action.")
            return render(
                request,
                "loan/review.html",
                {
                    "loan": loan,
                    "is_hr_reviewer": is_hr_reviewer,
                    "is_creator": is_creator,
                    "actions": actions,
                },
            )

        auth_user = authenticate(
            request,
            username=request.user.username,
            password=domain_password,
        )

        if not auth_user:
            messages.error(request, "Domain password is incorrect.")
            return render(
                request,
                "loan/review.html",
                {
                    "loan": loan,
                    "is_hr_reviewer": is_hr_reviewer,
                    "is_creator": is_creator,
                    "actions": actions,
                },
            )

        if is_hr_reviewer:
            if not hr_check_personal_file:
                messages.error(
                    request,
                    "Please confirm that Part A and B were checked against the applicant's personal file."
                )
                return render(
                    request,
                    "loan/review.html",
                    {
                        "loan": loan,
                        "is_hr_reviewer": is_hr_reviewer,
                        "is_creator": is_creator,
                        "actions": actions,
                    },
                )

            if not hr_check_conditions_of_service:
                messages.error(
                    request,
                    "Please confirm compliance with the Authority’s Conditions of Service and Labour Laws."
                )
                return render(
                    request,
                    "loan/review.html",
                    {
                        "loan": loan,
                        "is_hr_reviewer": is_hr_reviewer,
                        "is_creator": is_creator,
                        "actions": actions,
                    },
                )

        if action == "approve":
            # HR -> LOAN_COMMITTEE
            if is_hr_reviewer:
                next_group = Group.objects.filter(name="LOAN_COMMITTEE").first()

                if not next_group:
                    messages.error(request, "LOAN_COMMITTEE group is not configured.")
                    return render(
                        request,
                        "loan/review.html",
                        {
                            "loan": loan,
                            "is_hr_reviewer": is_hr_reviewer,
                            "is_creator": is_creator,
                            "actions": actions,
                        },
                    )

                loan.status = "UNDER_REVIEW"
                loan.current_holder = None
                loan.current_group = next_group
                loan.save()

                LoanAction.objects.create(
                    loan_application=loan,
                    action_by=request.user,
                    action="ENDORSE",
                    comment=comment or "Loan endorsed by HR and routed to Loan Committee."
                )

                messages.success(request, "Loan endorsed successfully and routed to Loan Committee.")
                _notify_creator_and_committee_after_hr_approval(request, loan)
                return redirect("loan:home")

            # LOAN COMMITTEE STAGE
            if loan.current_group and loan.current_group.name == "LOAN_COMMITTEE":
                # Chair path
                if is_committee_chair:
                    member_approvals = LoanAction.objects.filter(
                        loan_application=loan,
                        action="ENDORSE",
                        action_by__groups__name="LOAN_COMMITTEE",
                    ).distinct().count()

                    if member_approvals < 2:
                        messages.error(
                            request,
                            "At least two Loan Committee member endorsements are required before Chair approval."
                        )
                        return redirect("loan:home")

                    next_group = Group.objects.filter(name="DIRECTOR_FINANCE").first()

                    if not next_group:
                        messages.error(request, "DIRECTOR_FINANCE group is not configured.")
                        return redirect("loan:home")

                    loan.status = "UNDER_REVIEW"
                    loan.current_holder = None
                    loan.current_group = next_group
                    loan.save()

                    LoanAction.objects.create(
                        loan_application=loan,
                        action_by=request.user,
                        action="CHAIR_APPROVE",
                        comment=comment or "Loan approved by Loan Committee Chair and routed to Director of Finance."
                    )

                    messages.success(request, "Chair approval recorded and loan routed to Director of Finance.")
                    return redirect("loan:home")

                # Committee member endorsement path
                if is_committee_member:
                    already_approved = LoanAction.objects.filter(
                        loan_application=loan,
                        action_by=request.user,
                        action="ENDORSE",
                    ).exists()

                    if already_approved:
                        messages.error(request, "You have already approved this loan.")
                        return redirect("loan:home")

                    LoanAction.objects.create(
                        loan_application=loan,
                        action_by=request.user,
                        action="ENDORSE",
                        comment=comment or "Approved by Loan Committee member."
                    )

                    # Check if quorum reached (2 members)
                    member_approvals = LoanAction.objects.filter(
                        loan_application=loan,
                        action="ENDORSE",
                        action_by__groups__name="LOAN_COMMITTEE",
                    ).distinct().count()

                    if member_approvals >= 2:
                        _notify_chair_quorum_reached(request, loan)

                    messages.success(request, "Committee approval recorded.")
                    return redirect("loan:home")

            # DIRECTOR_FINANCE -> CEO
            if is_director_finance:
                next_group = Group.objects.filter(name="CEO").first()

                if not next_group:
                    messages.error(request, "CEO group is not configured.")
                    return redirect("loan:home")

                loan.status = "UNDER_REVIEW"
                loan.current_holder = None
                loan.current_group = next_group
                loan.save()

                LoanAction.objects.create(
                    loan_application=loan,
                    action_by=request.user,
                    action="ENDORSE",
                    comment=comment or "Loan endorsed by Director of Finance and routed to CEO."
                )

                _notify_creator_and_ceo_after_director_approval(request, loan)

                messages.success(request, "Loan endorsed successfully and routed to CEO.")
                return redirect("loan:home")

            # CEO final approval
            if is_ceo:
                loan.status = "APPROVED"
                loan.current_holder = None
                loan.current_group = None
                loan.save()

                LoanAction.objects.create(
                    loan_application=loan,
                    action_by=request.user,
                    action="CEO_APPROVE",
                    comment=comment or "Loan approved by CEO."
                )
                profile = TransportEmployeeProfile.objects.filter(user=loan.applicant).first()

                AccountsPreparedPaymentLine.objects.get_or_create(
                    loan=loan,
                    defaults={
                        "source_type": "LOAN_PAYMENT",
                        "status": "READY",
                        "beneficiary_name": loan.applicant.get_full_name() or loan.applicant.username,
                        "description": f"Loan disbursement - {loan.reference}",
                        "amount": loan.approved_amount or loan.requested_amount,
                        "bank_name": profile.bank_name if profile else "",
                        "account_name": profile.bank_account_name if profile else "",
                        "account_number": profile.bank_account_number if profile else "",
                        "sort_code": profile.bank_sort_code if profile else "",
                    },
                )


                _notify_creator_and_accounts_after_ceo_approval(request, loan)

                messages.success(request, "Loan approved successfully.")
                return redirect("loan:home")

            messages.error(request, "You are not allowed to approve this loan at this stage.")
            return redirect("loan:home")

        elif action == "reject":
            loan.status = "REJECTED"
            loan.current_holder = None
            loan.current_group = None
            loan.save()

            LoanAction.objects.create(
                loan_application=loan,
                action_by=request.user,
                action="REJECT",
                comment=comment or "Loan rejected."
            )

            # Identify who rejected
            if is_hr_reviewer:
                rejected_by = "HR"
            elif is_committee_member:
                rejected_by = "Loan Committee"
            elif is_committee_chair:
                rejected_by = "Loan Committee Chair"
            elif is_director_finance:
                rejected_by = "Director of Finance"
            elif is_ceo:
                rejected_by = "CEO"
            else:
                rejected_by = "Reviewer"

            _notify_creator_loan_rejected(request, loan, rejected_by)

            messages.success(request, "Loan rejected successfully.")
            return redirect("loan:home")

    return render(
        request,
        "loan/review.html",
        {
            "loan": loan,
            "is_hr_reviewer": is_hr_reviewer,
            "is_creator": is_creator,
            "actions": actions,
        },
    )
