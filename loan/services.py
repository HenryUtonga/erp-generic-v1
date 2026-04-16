from decimal import Decimal, ROUND_HALF_UP

from loan.models import LoanApplication, LoanType


class LoanEligibilityService:
    def __init__(self, gross_salary, net_salary):
        self.gross_salary = Decimal(str(gross_salary or 0))
        self.net_salary = Decimal(str(net_salary or 0))

    def calculate_monthly_repayment(self, amount, months, annual_interest_rate):
        amount = Decimal(str(amount or 0))
        months = int(months or 0)
        annual_interest_rate = Decimal(str(annual_interest_rate or 0))

        if months <= 0:
            return Decimal("0.00")

        if annual_interest_rate <= 0:
            monthly = amount / Decimal(months)
            return monthly.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        total_interest = amount * (annual_interest_rate / Decimal("100"))
        total_payable = amount + total_interest
        monthly = total_payable / Decimal(months)
        return monthly.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def has_same_active_loan(self, applicant, loan_type):
        return LoanApplication.objects.filter(
            applicant=applicant,
            loan_type=loan_type,
            status__in=["SUBMITTED", "UNDER_REVIEW", "APPROVED", "PROCESSED"],
        ).exists()

    def validate(self, applicant, loan_type, requested_amount, repayment_months):
        errors = []

        requested_amount = Decimal(str(requested_amount or 0))
        repayment_months = int(repayment_months or 0)

        if requested_amount <= 0:
            errors.append("Requested amount must be greater than zero.")

        if repayment_months <= 0:
            errors.append("Repayment months must be greater than zero.")

        if repayment_months > loan_type.max_months:
            errors.append(
                f"Repayment period cannot exceed {loan_type.max_months} months for {loan_type.name}."
            )

        max_amount = self.gross_salary * Decimal(str(loan_type.max_salary_multiplier))
        max_amount = max_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        if requested_amount > max_amount:
            errors.append(
                f"Requested amount exceeds the maximum allowed amount of MWK {max_amount} for {loan_type.name}."
            )

        if loan_type.min_salary_required and self.gross_salary < loan_type.min_salary_required:
            errors.append(
                f"{loan_type.name} requires a minimum salary of MWK {loan_type.min_salary_required}."
            )

        if not loan_type.allow_multiple and self.has_same_active_loan(applicant, loan_type):
            errors.append(
                f"You already have an active {loan_type.name} application or loan."
            )

        monthly_repayment = self.calculate_monthly_repayment(
            amount=requested_amount,
            months=repayment_months,
            annual_interest_rate=loan_type.interest_rate,
        )
        initial_ratio = Decimal("0.00")
        post_loan_net = self.net_salary - monthly_repayment
        post_loan_ratio = Decimal("0.00")

        if self.gross_salary <= 0:
            errors.append("Gross salary is missing. Loan eligibility cannot be calculated.")
        else:
            initial_ratio = (self.net_salary / self.gross_salary).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )
            post_loan_ratio = (post_loan_net / self.gross_salary).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )

            if initial_ratio <= Decimal("0.50"):
                errors.append(
                    "Applicant is not eligible because net salary is not more than 50% of gross salary."
                )

            if post_loan_ratio <= Decimal("0.50"):
                errors.append(
                    f"After the proposed monthly repayment of MWK {monthly_repayment}, "
                    "the applicant's net salary would fall to 50% or less of gross salary."
                )

        return {
            "ok": len(errors) == 0,
            "errors": errors,
            "gross_salary": self.gross_salary,
            "net_salary": self.net_salary,
            "max_amount": max_amount,
            "monthly_repayment": monthly_repayment,
            "initial_ratio": initial_ratio,
            "post_loan_ratio": post_loan_ratio,
        }
