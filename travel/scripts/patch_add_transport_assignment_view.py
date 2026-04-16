from pathlib import Path

path = Path("/opt/workflow/django/travel/views.py")
text = path.read_text()

if "TravelTransportAssignmentFormSet = modelformset_factory(" in text:
    print("Transport assignment view pieces already exist. No changes made.")
    raise SystemExit(0)

old_import = "from .forms import TravelRequestForm, TravelTravellerForm\n"
new_import = "from .forms import TravelRequestForm, TravelTravellerForm, TravelTransportAssignmentForm\n"
if old_import in text and new_import not in text:
    text = text.replace(old_import, new_import, 1)

old_models = "from .models import TravelAction, TravelGradeAllowance, TravelRequest\n"
new_models = "from .models import TravelAction, TravelGradeAllowance, TravelRequest, TravelVehicleAssignment\n"
if old_models in text and new_models not in text:
    text = text.replace(old_models, new_models, 1)

insert_after = """TravelTravellerFormSet = modelformset_factory(
    TravelRequest._meta.get_field("travellers").related_model,
    form=TravelTravellerForm,
    extra=10,
    can_delete=False,
)
"""

addition = """

TravelTransportAssignmentFormSet = modelformset_factory(
    TravelVehicleAssignment,
    form=TravelTransportAssignmentForm,
    extra=0,
    can_delete=False,
)
"""

if addition.strip() not in text:
    text = text.replace(insert_after, insert_after + addition, 1)

old_block = """    actions = travel.actions.select_related(
        "action_by",
        "from_user",
        "to_user",
    ).order_by("created_at")

    is_endorser = request.user.groups.filter(name="TRAVEL_ENDORSER").exists()
    is_approver = request.user.groups.filter(name="TRAVEL_APPROVER").exists()
    is_current_holder = travel.current_holder_id == request.user.id if travel.current_holder_id else False
"""

new_block = """    actions = travel.actions.select_related(
        "action_by",
        "from_user",
        "to_user",
    ).order_by("created_at")

    is_endorser = request.user.groups.filter(name="TRAVEL_ENDORSER").exists()
    is_approver = request.user.groups.filter(name="TRAVEL_APPROVER").exists()
    is_transport_officer = request.user.groups.filter(name="HR_TRANSPORT").exists()
    is_current_holder = travel.current_holder_id == request.user.id if travel.current_holder_id else False

    assignment_queryset = travel.vehicle_assignments.select_related(
        "assigned_driver_user"
    ).order_by("id")
"""

if old_block not in text:
    raise SystemExit("Could not find first insertion point in travel_detail().")
text = text.replace(old_block, new_block, 1)

old_return = """    return render(
        request,
        "travel/detail.html",
        {
            "travel": travel,
            "actions": actions,
            "is_endorser": is_endorser,
            "is_approver": is_approver,
            "is_current_holder": is_current_holder,
            "can_endorse": can_endorse,
            "can_request_changes": can_request_changes,
            "can_reject": can_reject,
            "can_approve": can_approve,
            "next_step_label": next_step_label,
            "vehicle_summary": _travel_vehicle_summary(travel),
        },
    )
"""

new_return = """    if request.method == "POST" and request.POST.get("form_name") == "transport_assignment":
        if not (is_transport_officer and travel.status == "APPROVED"):
            messages.error(request, "You are not allowed to update transport assignments for this travel request.")
            return redirect("travel:detail", travel_id=travel.id)

        assignment_formset = TravelTransportAssignmentFormSet(
            request.POST,
            queryset=assignment_queryset,
            prefix="assignments",
        )

        if assignment_formset.is_valid():
            saved_rows = 0
            for form in assignment_formset:
                if not hasattr(form, "cleaned_data") or not form.cleaned_data:
                    continue

                instance = form.save(commit=False)
                instance.travel_request = travel
                vehicle_identifier = (form.cleaned_data.get("vehicle_identifier") or "").strip()
                vehicle_type = form.cleaned_data.get("vehicle_type") or ""
                assigned_driver_user = form.cleaned_data.get("assigned_driver_user")
                assigned_driver_name = form.cleaned_data.get("assigned_driver_name") or ""

                instance.vehicle_identifier = vehicle_identifier
                instance.vehicle_type = vehicle_type
                instance.assigned_driver_user = assigned_driver_user
                instance.assigned_driver_name = assigned_driver_name
                instance.save()
                saved_rows += 1

            messages.success(request, f"Transport assignments updated successfully for {saved_rows} vehicle slot(s).")
            return redirect("travel:detail", travel_id=travel.id)
        else:
            messages.error(request, "Please correct the transport assignment errors below.")
    else:
        assignment_formset = TravelTransportAssignmentFormSet(
            queryset=assignment_queryset,
            prefix="assignments",
        )

    return render(
        request,
        "travel/detail.html",
        {
            "travel": travel,
            "actions": actions,
            "is_endorser": is_endorser,
            "is_approver": is_approver,
            "is_transport_officer": is_transport_officer,
            "is_current_holder": is_current_holder,
            "can_endorse": can_endorse,
            "can_request_changes": can_request_changes,
            "can_reject": can_reject,
            "can_approve": can_approve,
            "next_step_label": next_step_label,
            "vehicle_summary": _travel_vehicle_summary(travel),
            "assignment_formset": assignment_formset,
        },
    )
"""

if old_return not in text:
    raise SystemExit("Could not find return block in travel_detail().")
text = text.replace(old_return, new_return, 1)

path.write_text(text)
print("Updated django/travel/views.py")
