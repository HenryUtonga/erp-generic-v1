from pathlib import Path

path = Path("/opt/workflow/django/travel/forms.py")
text = path.read_text()

old_fields = '''        fields = [
            "internal_user",
            "full_name",
            "destination",
            "departure_date",
            "return_date",
            "number_of_nights",
            "travel_mode",
            "own_car_reg",
            "accommodation",
            "t_and_t_category",
            "commutation_rate",
            "subsistence_rate",
            "out_of_pocket_rate",
            "cost_code",
            "is_external",
        ]
'''

new_fields = '''        fields = [
            "internal_user",
            "full_name",
            "destination",
            "departure_date",
            "return_date",
            "number_of_nights",
            "travel_mode",
            "own_car_reg",
            "allowance_type",
            "accommodation",
            "t_and_t_category",
            "commutation_rate",
            "subsistence_rate",
            "out_of_pocket_rate",
            "cost_code",
            "is_external",
        ]
'''

if old_fields not in text:
    raise SystemExit("TravelTravellerForm fields block not found.")
text = text.replace(old_fields, new_fields, 1)

old_widgets = '''            "travel_mode": forms.Select(attrs={"class": "form-select"}),
            "own_car_reg": forms.TextInput(attrs={"class": "form-control"}),
            "accommodation": forms.TextInput(attrs={"class": "form-control"}),
            "t_and_t_category": forms.TextInput(attrs={"class": "form-control"}),
'''

new_widgets = '''            "travel_mode": forms.Select(attrs={"class": "form-select"}),
            "own_car_reg": forms.TextInput(attrs={"class": "form-control"}),
            "allowance_type": forms.Select(attrs={"class": "form-select"}),
            "accommodation": forms.TextInput(attrs={"class": "form-control"}),
            "t_and_t_category": forms.TextInput(attrs={"class": "form-control"}),
'''

if old_widgets not in text:
    raise SystemExit("TravelTravellerForm widgets block not found.")
text = text.replace(old_widgets, new_widgets, 1)

old_required = '''        self.fields["destination"].required = False
        self.fields["departure_date"].required = False
        self.fields["return_date"].required = False
        self.fields["own_car_reg"].required = False
        self.fields["accommodation"].required = False
        self.fields["internal_user"].label_from_instance = self._user_label
'''

new_required = '''        self.fields["destination"].required = False
        self.fields["departure_date"].required = False
        self.fields["return_date"].required = False
        self.fields["own_car_reg"].required = False
        self.fields["allowance_type"].required = False
        self.fields["accommodation"].required = False
        self.fields["internal_user"].label_from_instance = self._user_label
'''

if old_required not in text:
    raise SystemExit("TravelTravellerForm required block not found.")
text = text.replace(old_required, new_required, 1)

old_clean = '''        travel_mode = cleaned.get("travel_mode")
        own_car_reg = (cleaned.get("own_car_reg") or "").strip()

        if not internal_user and not full_name:
            self.add_error("internal_user", "Select an internal traveller or enter the traveller name.")

        if is_external and internal_user:
            self.add_error("internal_user", "External travellers should not have an internal user selected.")

        if departure_date and return_date and return_date < departure_date:
            self.add_error("return_date", "Return date cannot be earlier than departure date.")

        if travel_mode == "PRIVATE_CAR" and not own_car_reg:
            self.add_error("own_car_reg", "Own car registration is required for private car travel.")

        if departure_date and return_date:
            cleaned["number_of_nights"] = (return_date - departure_date).days
        else:
            cleaned["number_of_nights"] = 0
'''

new_clean = '''        travel_mode = cleaned.get("travel_mode")
        own_car_reg = (cleaned.get("own_car_reg") or "").strip()
        allowance_type = cleaned.get("allowance_type")
        accommodation = (cleaned.get("accommodation") or "").strip()

        if not internal_user and not full_name:
            self.add_error("internal_user", "Select an internal traveller or enter the traveller name.")

        if is_external and internal_user:
            self.add_error("internal_user", "External travellers should not have an internal user selected.")

        if departure_date and return_date and return_date < departure_date:
            self.add_error("return_date", "Return date cannot be earlier than departure date.")

        if travel_mode == "PRIVATE_CAR" and not own_car_reg:
            self.add_error("own_car_reg", "Own car registration is required for private car travel.")

        if allowance_type in ["SUBSISTENCE", "OUT_OF_POCKET"] and not accommodation:
            self.add_error("accommodation", "Accommodation/hotel is required for subsistence or out-of-pocket travel.")

        if allowance_type == "COMMUTATION":
            cleaned["accommodation"] = ""

        if departure_date and return_date:
            cleaned["number_of_nights"] = (return_date - departure_date).days
        else:
            cleaned["number_of_nights"] = 0
'''

if old_clean not in text:
    raise SystemExit("TravelTravellerForm clean block not found.")
text = text.replace(old_clean, new_clean, 1)

path.write_text(text)
print(f"Patched: {path}")
