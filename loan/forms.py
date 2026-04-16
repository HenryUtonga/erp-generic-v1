from django import forms
from loan.models import LoanApplication, LoanType


class LoanApplicationForm(forms.ModelForm):
    gross_salary = forms.DecimalField(
        label="Gross Salary",
        required=False,
        decimal_places=2,
        max_digits=12,
        widget=forms.NumberInput(attrs={"readonly": "readonly", "class": "form-control"}),
    )
    class Meta:
        model = LoanApplication
        fields = [
            "applicant_full_name",
            "position",
            "first_appointment_date",
            "terms_of_appointment",
            "age",
            "gross_salary",
            "present_salary",
            "purpose",
            "loan_type",
            "requested_amount",
            "repayment_months",
            "consent_accepted",
        ]
        widgets = {
            "applicant_full_name": forms.TextInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "position": forms.TextInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "first_appointment_date": forms.DateInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "terms_of_appointment": forms.TextInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "age": forms.NumberInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "present_salary": forms.NumberInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "purpose": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "loan_type": forms.Select(attrs={"class": "form-select"}),
            "requested_amount": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
            "repayment_months": forms.NumberInput(
                attrs={"class": "form-control", "min": "1"}
            ),
            "consent_accepted": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["loan_type"].queryset = LoanType.objects.all().order_by("name")
        self.fields["loan_type"].empty_label = "Select loan type"

    def clean_consent_accepted(self):
        consent = self.cleaned_data.get("consent_accepted")
        if not consent:
            raise forms.ValidationError(
                "You must accept the acknowledgement of debt and recovery conditions."
            )
        return consent
