from pathlib import Path

ROOT = Path("/opt/workflow/django")
TARGET = "|floatformat:2|intcomma"
REPLACEMENT = "|intcomma"

files_changed = []

for path in ROOT.rglob("*.html"):
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        print(f"SKIP {path}: {e}")
        continue

    if TARGET not in text:
        continue

    backup = path.with_name(path.name + ".bak_rulefix")
    if not backup.exists():
        backup.write_text(text, encoding="utf-8")

    new_text = text.replace(TARGET, REPLACEMENT)
    path.write_text(new_text, encoding="utf-8")
    count = text.count(TARGET)
    files_changed.append((str(path), count))

if not files_changed:
    print("No files changed.")
else:
    print("Updated files:")
    for f, c in files_changed:
        print(f" - {f}  ({c} replacements)")

