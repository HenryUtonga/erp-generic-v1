from pathlib import Path

views_path = Path("/opt/workflow/django/memo/views.py")
detail_tpl_path = Path("/opt/workflow/django/memo/templates/memo/detail.html")
create_tpl_path = Path("/opt/workflow/django/memo/templates/memo/create.html")

views_text = views_path.read_text()
detail_text = detail_tpl_path.read_text()
create_text = create_tpl_path.read_text()

old_detail_to = """          <div class="memo-label">To</div>
          <div class="memo-value">
            <div class="memo-display-field">
              {{ memo.to_user.get_full_name|default:memo.to_user.username|default:"—" }}
            </div>
          </div>"""

new_detail_to = """          <div class="memo-label">To</div>
          <div class="memo-value">
            <div class="memo-display-field">
              {% if memo.to_user %}
                {{ memo.to_user.get_full_name|default:memo.to_user.username }}
              {% else %}
                —
              {% endif %}
            </div>
          </div>"""

if old_detail_to in detail_text:
    detail_text = detail_text.replace(old_detail_to, new_detail_to, 1)
else:
    print("Detail null-safe To block already patched or not found.")

old_edit_submit = """            if action_type == "submit":
                if not domain_password:
                    form.add_error("domain_password", "Please enter your domain password to submit.")
                else:
                    auth_user = authenticate(
                        request,
                        username=request.user.username,
                        password=domain_password,
                    )
                    if auth_user is None:
                        form.add_error("domain_password", "Domain password is incorrect.")

            if action_type == "submit" and not form.errors:
                if memo.status == "AMENDMENTS_REQUESTED":
                    if request.user == memo.creator:
                        selected_endorser = form.cleaned_data.get("through_user")

                        if not selected_endorser:
                            form.add_error("through_user", "Please select an endorser before submitting.")
                        else:
                            memo.status = "SUBMITTED"
                            memo.current_holder = selected_endorser
                            memo.through_user = selected_endorser
                            submit_comment = "Memo resubmitted by creator after amendments"

                    elif request.user == memo.current_holder:
                        ceo_user = get_memo_ceo_user()

                        if ceo_user is None:
                            form.add_error(None, "No CEO approver is configured in MEMO_CEO.")
                        else:
                            memo.status = "ENDORSED"
                            memo.current_holder = ceo_user
                            submit_comment = "Memo resubmitted by endorser after CEO amendments"

                    else:
                        form.add_error(None, "You are not allowed to resubmit this memo.")

                else:
                    selected_endorser = form.cleaned_data.get("through_user")

                    if not selected_endorser:
                        form.add_error("through_user", "Please select an endorser before submitting.")
                    else:
                        memo.status = "SUBMITTED"
                        memo.current_holder = selected_endorser
                        memo.through_user = selected_endorser
                        submit_comment = "Memo resubmitted after amendments"
"""

new_edit_submit = """            if action_type == "submit":
                selected_to_user = form.cleaned_data.get("to_user")
                selected_endorser = form.cleaned_data.get("through_user")

                if not selected_to_user:
                    form.add_error("to_user", "Please select the recipient before submitting.")
                if not domain_password:
                    form.add_error("domain_password", "Please enter your domain password to submit.")
                else:
                    auth_user = authenticate(
                        request,
                        username=request.user.username,
                        password=domain_password,
                    )
                    if auth_user is None:
                        form.add_error("domain_password", "Domain password is incorrect.")

            if action_type == "submit" and not form.errors:
                if memo.status == "AMENDMENTS_REQUESTED":
                    if request.user == memo.creator:
                        selected_to_user = form.cleaned_data.get("to_user")
                        selected_endorser = form.cleaned_data.get("through_user")

                        if not selected_to_user:
                            form.add_error("to_user", "Please select the recipient before submitting.")
                        elif not selected_endorser:
                            form.add_error("through_user", "Please select an endorser before submitting.")
                        else:
                            memo.status = "SUBMITTED"
                            memo.to_user = selected_to_user
                            memo.current_holder = selected_endorser
                            memo.through_user = selected_endorser
                            submit_comment = "Memo resubmitted by creator after amendments"

                    elif request.user == memo.current_holder:
                        ceo_user = get_memo_ceo_user()

                        if ceo_user is None:
                            form.add_error(None, "No CEO approver is configured in MEMO_CEO.")
                        else:
                            memo.status = "ENDORSED"
                            memo.current_holder = ceo_user
                            submit_comment = "Memo resubmitted by endorser after CEO amendments"

                    else:
                        form.add_error(None, "You are not allowed to resubmit this memo.")

                else:
                    selected_to_user = form.cleaned_data.get("to_user")
                    selected_endorser = form.cleaned_data.get("through_user")

                    if not selected_to_user:
                        form.add_error("to_user", "Please select the recipient before submitting.")
                    elif not selected_endorser:
                        form.add_error("through_user", "Please select an endorser before submitting.")
                    else:
                        memo.to_user = selected_to_user
                        memo.status = "SUBMITTED"
                        memo.current_holder = selected_endorser
                        memo.through_user = selected_endorser
                        submit_comment = "Memo resubmitted after amendments"
"""

if old_edit_submit not in views_text:
    raise SystemExit("memo_edit submit block not found.")
views_text = views_text.replace(old_edit_submit, new_edit_submit, 1)

enter_script = """
<script>
document.addEventListener("DOMContentLoaded", function () {
  const form = document.querySelector("form[method='post']");
  if (!form) return;

  form.addEventListener("keydown", function (event) {
    if (event.key !== "Enter") return;

    const target = event.target;
    const tag = (target.tagName || "").toLowerCase();
    const type = (target.type || "").toLowerCase();

    if (tag === "textarea") return;
    if (type === "submit" || type === "button") return;
    if (target.closest(".tox")) return;

    event.preventDefault();

    const submitBtn = form.querySelector('button[type="submit"][name="action_type"][value="submit"]');
    if (submitBtn) {
      submitBtn.click();
    } else {
      form.requestSubmit();
    }
  });
});
</script>
"""

if enter_script.strip() not in create_text:
    if "{% endblock %}" not in create_text:
        raise SystemExit("Could not find endblock in memo create template.")
    create_text = create_text.replace("{% endblock %}", enter_script + "\n\n{% endblock %}", 1)

views_path.write_text(views_text)
detail_tpl_path.write_text(detail_text)
create_tpl_path.write_text(create_text)

print(f"Patched: {views_path}")
print(f"Patched: {detail_tpl_path}")
print(f"Patched: {create_tpl_path}")
