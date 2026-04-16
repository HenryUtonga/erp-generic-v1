from pathlib import Path

ROOT = Path("/opt/workflow/django")
TARGETS = [
    "|intcomma",
    "|floatformat:2",
]
HTML_EXT = ".html"

files_changed = []

for path in ROOT.rglob(f"*{HTML_EXT}"):
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        print(f"SKIP {path}: {e}")
        continue

    original = text

    # Only change templates that already use numeric formatting
    if "|intcomma" in text:
        text = text.replace("|intcomma", "|money")

    # Clean up patterns like |floatformat:2|money -> |money
    text = text.replace("|floatformat:2|money", "|money")

    # Clean up patterns like |money|default:"" if needed? keep as-is
    # Do not touch anything else

    if text != original:
        backup = path.with_name(path.name + ".bak_moneyrule")
        if not backup.exists():
            backup.write_text(original, encoding="utf-8")
        path.write_text(text, encoding="utf-8")
        files_changed.append(str(path))

if not files_changed:
    print("No files changed.")
else:
    print("Updated files:")
    for f in files_changed:
        print(f" - {f}")
