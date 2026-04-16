from pathlib import Path

path = Path("/opt/workflow/django/travel/templates/travel/create.html")
text = path.read_text()

if "addInternalTraveller" in text:
    print("Add traveller JS already exists. No changes made.")
    raise SystemExit(0)

js_block = """
<script>
document.addEventListener("DOMContentLoaded", function () {

  function cloneRow(isExternal) {
    const totalForms = document.getElementById("id_travellers-TOTAL_FORMS");
    let index = parseInt(totalForms.value);

    const tableBodies = document.querySelectorAll(".travel-table tbody");
    if (!tableBodies.length) return;

    // pick correct table
    const targetTable = isExternal ? tableBodies[1] : tableBodies[0];
    const rows = targetTable.querySelectorAll("tr");
    if (!rows.length) return;

    const lastRow = rows[rows.length - 1];
    const newRow = lastRow.cloneNode(true);

    // update all inputs
    newRow.querySelectorAll("input, select, textarea").forEach(el => {
      if (el.name) {
        el.name = el.name.replace(/travellers-\\d+-/, `travellers-${index}-`);
      }
      if (el.id) {
        el.id = el.id.replace(/travellers-\\d+-/, `travellers-${index}-`);
      }

      if (el.type !== "hidden") {
        el.value = "";
      }

      if (el.name && el.name.includes("is_external")) {
        el.checked = isExternal;
      }
    });

    targetTable.appendChild(newRow);

    totalForms.value = index + 1;
  }

  const internalBtn = document.querySelector("button:contains('Internal')");
  const externalBtn = document.querySelector("button:contains('External')");

  const buttons = document.querySelectorAll("button");

  buttons.forEach(btn => {
    if (btn.textContent.includes("Add Internal")) {
      btn.addEventListener("click", function () {
        cloneRow(false);
      });
    }
    if (btn.textContent.includes("Add External")) {
      btn.addEventListener("click", function () {
        cloneRow(true);
      });
    }
  });

});
</script>
"""

# insert before closing block
if "</script>" in text:
    text = text.replace("</script>\n\n{% endblock %}", "</script>\n" + js_block + "\n{% endblock %}")

path.write_text(text)
print("Added Add Traveller functionality")
