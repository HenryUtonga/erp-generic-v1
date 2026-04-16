from django.db.models import Max

from loan.models import LoanApplication


def get_next_loan_number(filing_index):
    """
    Returns the next loan number for a given filing index.

    Example:
    MERA/ADMIN/14/3/3 has:
        1, 2, 3
    next becomes:
        4
    """
    result = LoanApplication.objects.filter(
        filing_index=filing_index
    ).aggregate(
        max_number=Max("loan_number")
    )

    current_max = result["max_number"] or 0
    return current_max + 1


def build_loan_reference(filing_index):
    """
    Builds the final reference like:
    MERA/ADMIN/14/3/3/4
    """
    next_number = get_next_loan_number(filing_index)
    return f"{filing_index.full_path}/{next_number}", next_number
