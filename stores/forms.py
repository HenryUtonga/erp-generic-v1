from django import forms
from .models import StoreItem, StoreCategory, StoreRequest

class StoreItemForm(forms.ModelForm):
    class Meta:
        model = StoreItem
        fields = ["name", "category", "quantity_available", "reorder_level"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "quantity_available": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "reorder_level": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = StoreCategory.objects.all().order_by("name")
        self.fields["category"].empty_label = "Select category"

class StoreRequestForm(forms.ModelForm):
    class Meta:
        model = StoreRequest
        fields = ["item", "quantity_requested", "purpose"]
        widgets = {
            "item": forms.Select(attrs={"class": "form-select"}),
            "quantity_requested": forms.NumberInput(attrs={"class": "form-control", "min": "1"}),
            "purpose": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["item"].queryset = StoreItem.objects.select_related("category").order_by("category__name", "name")
        self.fields["item"].empty_label = "Select item"

    def clean_quantity_requested(self):
        quantity = self.cleaned_data.get("quantity_requested")
        if quantity is None or quantity < 1:
            raise forms.ValidationError("Quantity requested must be at least 1.")
        return quantity
