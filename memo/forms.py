from django import forms
from django.contrib.auth import get_user_model
from sage_integration.models import SageExpenseMap

from .models import FilingIndex, Memo, MemoType

User = get_user_model()


class MemoForm(forms.ModelForm):
    domain_password = forms.CharField(
        label="Confirm domain password",
        required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        help_text="Required only when submitting the memo.",
    )

    expense_group = forms.CharField(
        required=False,
        widget=forms.Select(
            attrs={"class": "form-select"},
            choices=[
                ("", "Select expense group"),
                ("Software", "Software"),
                ("Travel", "Travel"),
                ("Procurement", "Procurement"),
                ("Operations", "Operations"),
                ("Administration", "Administration"),
            ],
        ),
    )

    expense_item = forms.CharField(
        required=False,
        widget=forms.Select(
            attrs={"class": "form-select"},
            choices=[
                ("", "Select expense item"),
            ],
        ),
    )

    class Meta:
        model = Memo
        fields = [
            "memo_type",
            "to_user",
            "through_user",
            "subject",
            "body",
            "budget_code",
            "expense_group",
            "expense_item",
            "supporting_document_url",
            "signature_name",
            "requested_payment_amount",
            "estimated_cost"
        ]
        widgets = {
            "memo_type": forms.Select(attrs={"class": "form-select"}),
            "to_user": forms.Select(attrs={"class": "form-select"}),
            "through_user": forms.Select(attrs={"class": "form-select"}),
            "subject": forms.TextInput(attrs={"class": "form-control"}),
            "requested_payment_amount": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 12}),
            "budget_code": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Required for travel/procurement memos"}
            ),
            "expense_group": forms.Select(attrs={"class": "form-select"}),
            "expense_item": forms.Select(attrs={"class": "form-select"}),
            "supporting_document_url": forms.URLInput(
                attrs={"class": "form-control", "placeholder": "Paste DSpace document link"}
            ),
            "signature_name": forms.TextInput(attrs={"class": "form-control"}),
            "estimated_cost": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),

        }

    def __init__(self, *args, **kwargs):
        department_code = kwargs.pop("department_code", None)
        super().__init__(*args, **kwargs)

        filing_qs = FilingIndex.objects.filter(is_active=True).order_by("full_path")
        if department_code:
            filing_qs = filing_qs.filter(full_path__startswith=f"MERA/{department_code}")

        staff_qs = User.objects.filter(is_active=True).order_by("first_name", "last_name", "username")

        # Endorsers must come from MEMO_ENDORSER group
        endorser_qs = User.objects.filter(
            is_active=True,
            groups__name="MEMO_ENDORSER"
        ).distinct().order_by("first_name", "last_name", "username")

        self.department_code = department_code
        self.filing_queryset = filing_qs

        group_choices = [("", "Select expense group")]
        if department_code:
            groups = (
                SageExpenseMap.objects.filter(
                    department_code=department_code,
                    is_active=True,
                )
                .values_list("expense_group", flat=True)
                .distinct()
                .order_by("expense_group")
            )
            group_choices.extend((g, g) for g in groups if g)

        self.fields["expense_group"].widget.choices = group_choices

        self.fields["memo_type"].queryset = MemoType.objects.filter(is_active=True).order_by("sort_order", "name")
        self.fields["memo_type"].empty_label = "Select memo type"


        # 'To' can still be any staff
        self.fields["to_user"].queryset = staff_qs

        # 'Through' must be an endorser
        self.fields["through_user"].queryset = endorser_qs
        self.fields["to_user"].required = False
        self.fields["through_user"].required = False
        self.fields["expense_group"].required = False
        self.fields["expense_item"].required = False
        self.fields["to_user"].label_from_instance = self._user_label
        self.fields["through_user"].label_from_instance = self._user_label

    def _user_label(self, user):
        full_name = (user.get_full_name() or "").strip()
        if full_name:
            return f"{full_name} - {user.username}"
        return user.username

    def clean(self):
        cleaned = super().clean()
        memo_type = cleaned.get("memo_type")
        budget_code = (cleaned.get("budget_code") or "").strip()

        memo_type_code = ""
        if memo_type:
            memo_type_code = getattr(memo_type, "code", "") or ""

        if memo_type_code in ["TRAVEL_REQUEST", "PROCUREMENT_REQUEST"] and not budget_code:
            self.add_error(
                "budget_code",
                "Budget line is required for travel and procurement memos.",
            )
        requested_payment_amount = cleaned.get("requested_payment_amount")
        estimated_cost = cleaned.get("estimated_cost")
        if memo_type_code == "PAYMENT_REQUEST" and not requested_payment_amount:
            self.add_error(
                "requested_payment_amount",
                "Payment amount is required for request payment memos.",
            )
        if memo_type_code == "PROCUREMENT_REQUEST" and not estimated_cost:
            self.add_error(
                "estimated_cost",
                "Estimated cost is required for purchase of goods/services memos.",
            )

        return cleaned
