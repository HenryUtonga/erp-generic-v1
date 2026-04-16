from pathlib import Path

path = Path("/opt/workflow/django/memo/templates/memo/detail.html")
text = path.read_text()

script = """
<script>
document.addEventListener("DOMContentLoaded", function () {
  const workflowForm = document.querySelector('form[action*="/memo/"][action*="/action/"]');
  if (!workflowForm) return;

  workflowForm.addEventListener("keydown", function (event) {
    if (event.key !== "Enter") return;

    const target = event.target;
    const tag = (target.tagName || "").toLowerCase();
    const type = (target.type || "").toLowerCase();

    if (tag === "textarea") return;
    if (type === "submit" || type === "button") return;
    if (type === "select-one") return;

    event.preventDefault();

    const approveBtn = workflowForm.querySelector('button[type="submit"][name="action_type"][value="approve"]');
    const endorseBtn = workflowForm.querySelector('button[type="submit"][name="action_type"][value="endorse"]');
    const submitBtn = approveBtn || endorseBtn;

    if (submitBtn) {
      submitBtn.click();
    } else {
      workflowForm.requestSubmit();
    }
  });
});
</script>
"""

if script.strip() in text:
    raise SystemExit("Enter-key script already present.")

if "{% endblock %}" not in text:
    raise SystemExit("Could not find endblock in detail template.")

text = text.replace("{% endblock %}", script + "\n\n{% endblock %}", 1)
path.write_text(text)

print(f"Patched: {path}")
