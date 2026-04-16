from loan.models import LoanType

def run():
    data = [
        {
            "name": "General Purpose Loan",
            "code": "GENERAL",
            "interest_rate": 10,
            "max_salary_multiplier": 12,
            "max_months": 72,
            "is_interest_free": False,
            "allow_multiple": False,
        },
        {
            "name": "Motor Vehicle Loan",
            "code": "CAR",
            "interest_rate": 10,
            "max_salary_multiplier": 12,
            "max_months": 72,
            "is_interest_free": False,
            "min_salary_required": 25000,
            "allow_multiple": False,
        },
        {
            "name": "Educational Loan",
            "code": "EDUCATION",
            "interest_rate": 0,
            "max_salary_multiplier": 6,
            "max_months": 36,
            "is_interest_free": True,
            "allow_multiple": False,
        },
        {
            "name": "Emergency Advance",
            "code": "EMERGENCY",
            "interest_rate": 0,
            "max_salary_multiplier": 2,
            "max_months": 6,
            "is_interest_free": True,
            "allow_multiple": False,
        },
        {
            "name": "House Loan",
            "code": "HOUSE",
            "interest_rate": 5,
            "max_salary_multiplier": 24,
            "max_months": 72,
            "is_interest_free": False,
            "allow_multiple": False,
        },
        {
            "name": "Motor Cycle Loan",
            "code": "MOTORCYCLE",
            "interest_rate": 10,
            "max_salary_multiplier": 12,
            "max_months": 72,
            "is_interest_free": False,
            "allow_multiple": False,
        },
        {
            "name": "Bicycle Loan",
            "code": "BICYCLE",
            "interest_rate": 10,
            "max_salary_multiplier": 1,
            "max_months": 6,
            "is_interest_free": False,
            "allow_multiple": False,
        },
    ]

    for item in data:
        LoanType.objects.update_or_create(
            code=item["code"],
            defaults=item
        )

    print("Loan types seeded successfully")
