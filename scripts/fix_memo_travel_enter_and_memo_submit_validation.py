from pathlib import Path

memo_views = Path("/opt/workflow/django/memo/views.py")
memo_template = Path("/opt/workflow/django/memo/templates/memo/create.html")
travel_template = Path("/opt/workflow/django/travel/templates/travel/create.html")

memo_views_text = memo_views.read_text()
memo_template_text = memo_template.read_text()
travel_template_text = travel_template.read_text()

old_submit_check = """            if action_type == "submit":
                selected_endorser = form.cleaned_data.get("through_user")
                domain_password = form.cleaned_data.get("domain_password", "").strip()

                if not selected_endorser:
                    form.add_error("through_user", "Please select an endorser before submitting.")
                elif not domain_password:
                    form.add_error("domain_password", "Please enter your domain password to submit.")
                else:
                    auth_user = authenticate(
                        request,
                        username=request.user.username,
                        password=domain_password,
                    )
                    if auth_user is None:
                        form.add_error("domain_password", "Domain password is incorrect.")
                    else:
                        memo.status = "SUBMITTED"
                        memo.to_user = form.cleaned_data.get("to_user")
                        memo.through_user = selected_endorser
                        memo.current_holder = selected_endorser
"""

new_submit_check = """            if action_type == "submit":
                selected_to_user = form.cleaned_data.get("to_user")
                selected_endorser = form.cleaned_data.get("through_user")
                domain_password = form.cleaned_data.get("domain_password", "").strip()

                if not selected_to_user:
                    form.add_error("to_user", "Please select the recipient before submitting.")
                if not selected_endorser:
                    form.add_error("through_user", "Please select an endorser before submitting.")
                if not domain_password:
                    form.add_error("domain_password", "Please enter your domain password to submit.")

                if selected_to_user and selected_endorser and domain_password:
                    auth_user = authenticate(
                        request,
                        username=request.user.username,
                        password=domain_password,
                    )
                    if auth_user is None:
                        form.add_error("domain_password", "Domain password is incorrect.")
                    else:
                        memo.status = "SUBMITTED"
                        memo.to_user = selected_to_user
                        memo.through_user = selected_endorser
                        memo.current_holder = selected_endorser
"""

if old_submit_check not in memo_views_text:
    raise SystemExit("Memo create submit validation block not found.")

memo_views_text = memo_views_text.replace(old_submit_check, new_submit_check, 1)

old_memo_buttons = """<div class="memo-actions">

<button type="submit" name="action_type" value="draft" class="btn btn-light">
Save Draft
</button>

<button type="submit" name="action_type" value="submit" class="btn btn-primary">
Submit Memo
</button>

<a href="{% url 'memo:home' %}" class="btn btn-outline-secondary">
Cancel
</a>

</div>"""

new_memo_buttons = """<div class="memo-actions">

<button type="submit" name="action_type" value="submit" class="btn btn-primary">
Submit Memo
</button>

<button type="submit" name="action_type" value="draft" class="btn btn-light">
Save Draft
</button>

<a href="{% url 'memo:home' %}" class="btn btn-outline-secondary">
Cancel
</a>

</div>"""

if old_memo_buttons not in memo_template_text:
    raise SystemExit("Memo action buttons block not found.")

memo_template_text = memo_template_text.replace(old_memo_buttons, new_memo_buttons, 1)

old_travel_buttons = """<div class="memo-actions">
<button type="submit" name="action_type" value="draft" class="btn btn-secondary">
Save Draft
</button>

<button type="submit" name="action_type" value="submit" class="btn btn-success">
Submit Travel Request
</button>
</div>"""

new_travel_buttons = """<div class="memo-actions">
<button type="submit" name="action_type" value="submit" class="btn btn-success">
Submit Travel Request
</button>

<button type="submit" name="action_type" value="draft" class="btn btn-secondary">
Save Draft
</button>
</div>"""

if old_travel_buttons not in travel_template_text:
    raise SystemExit("Travel action buttons block not found.")

travel_template_text = travel_template_text.replace(old_travel_buttons, new_travel_buttons, 1)

memo_views.write_text(memo_views_text)
memo_template.write_text(memo_template_text)
travel_template.write_text(travel_template_text)

print(f"Patched: {memo_views}")
print(f"Patched: {memo_template}")
print(f"Patched: {travel_template}")
