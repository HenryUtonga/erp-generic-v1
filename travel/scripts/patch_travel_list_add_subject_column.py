from pathlib import Path

path = Path("/opt/workflow/django/travel/templates/travel/list.html")
text = path.read_text()

if "Memo Subject" in text:
    print("Subject column already added. No changes made.")
    raise SystemExit(0)

def add_subject_column(block):
    block = block.replace(
        "<th style=\"width:160px;\">Memo</th>\n              <th>Purpose</th>",
        "<th style=\"width:160px;\">Memo</th>\n              <th>Subject</th>\n              <th>Purpose</th>"
    )

    block = block.replace(
        "<td>{{ travel.memo.reference }}</td>\n              <td>{{ travel.purpose_of_travel|truncatechars:80 }}</td>",
        "<td>{{ travel.memo.reference }}</td>\n"
        "              <td>{{ travel.memo.subject|default:travel.purpose_of_travel|truncatechars:80 }}</td>\n"
        "              <td>{{ travel.purpose_of_travel|truncatechars:80 }}</td>"
    )

    return block


sections = [
    "Needs Action",
    "Completed",
    "In Progress",
    "My Completed Travels"
]

for section in sections:
    if section in text:
        parts = text.split(section)
        new_text = parts[0]
        for part in parts[1:]:
            updated = add_subject_column(part)
            new_text += section + updated
        text = new_text

path.write_text(text)
print("Updated travel list template with Subject column")
