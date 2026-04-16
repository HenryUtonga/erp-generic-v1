from django.db.models import Max

from memo.models import Memo


def get_next_memo_number(filing_index):
    """
    Returns the next memo number for the exact filing path.

    Example:
    MERA/ADMIN/20 has:
        1, 2, 3
    next becomes:
        4
    """
    result = Memo.objects.filter(filing_index=filing_index).aggregate(
        max_number=Max("memo_number")
    )
    current_max = result["max_number"] or 0
    return current_max + 1


def build_memo_reference(filing_index):
    """
    Builds the final reference like:
    MERA/ADMIN/20/4
    """
    next_number = get_next_memo_number(filing_index)
    return f"{filing_index.full_path}/{next_number}", next_number
