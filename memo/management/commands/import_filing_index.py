import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from memo.models import FilingIndex


class Command(BaseCommand):
    help = "Import MERA filing index from CSV into memo.FilingIndex"

    def add_arguments(self, parser):
        parser.add_argument(
            "--csv",
            default="/opt/workflow/data/memo/filing_index_import.csv",
            help="Absolute path to the CSV import file",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing FilingIndex records before import",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        csv_path = Path(options["csv"])

        if not csv_path.exists():
            raise CommandError(f"CSV file not found: {csv_path}")

        if options["clear"]:
            self.stdout.write(self.style.WARNING("Deleting existing FilingIndex records..."))
            FilingIndex.objects.all().delete()

        rows = []
        with csv_path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            required = {
                "full_path",
                "parent_path",
                "code_part",
                "title",
                "is_confidential",
                "is_active",
                "notes",
            }
            missing = required - set(reader.fieldnames or [])
            if missing:
                raise CommandError(f"Missing CSV columns: {', '.join(sorted(missing))}")

            for row in reader:
                full_path = (row.get("full_path") or "").strip()
                parent_path = (row.get("parent_path") or "").strip()
                code_part = (row.get("code_part") or "").strip()
                title = (row.get("title") or "").strip()
                is_confidential = (row.get("is_confidential") or "").strip().lower() == "true"
                is_active = (row.get("is_active") or "").strip().lower() == "true"
                notes = (row.get("notes") or "").strip()

                if not full_path or not code_part or not title:
                    continue

                rows.append(
                    {
                        "full_path": full_path,
                        "parent_path": parent_path,
                        "code_part": code_part,
                        "title": title,
                        "is_confidential": is_confidential,
                        "is_active": is_active,
                        "notes": notes,
                    }
                )

        created = 0
        updated = 0
        deferred = rows[:]
        max_passes = 20
        imported_paths = set(FilingIndex.objects.values_list("full_path", flat=True))

        for _ in range(max_passes):
            if not deferred:
                break

            next_deferred = []
            progress_this_pass = 0

            for row in deferred:
                parent = None
                parent_path = row["parent_path"]

                if parent_path:
                    try:
                        parent = FilingIndex.objects.get(full_path=parent_path)
                    except FilingIndex.DoesNotExist:
                        next_deferred.append(row)
                        continue

                level = len([part for part in row["full_path"].split("/") if part])

                obj, was_created = FilingIndex.objects.update_or_create(
                    full_path=row["full_path"],
                    defaults={
                        "organization_code": "MERA",
                        "department_code": self._get_department_code(row["full_path"]),
                        "parent": parent,
                        "code_part": row["code_part"],
                        "title": row["title"],
                        "level": level,
                        "is_confidential": row["is_confidential"],
                        "is_active": row["is_active"],
                    },
                )

                imported_paths.add(obj.full_path)
                progress_this_pass += 1
                if was_created:
                    created += 1
                else:
                    updated += 1

            if progress_this_pass == 0:
                unresolved = "\n".join(
                    f'- {row["full_path"]} (missing parent: {row["parent_path"]})'
                    for row in next_deferred[:20]
                )
                raise CommandError(
                    "Import stopped because some parent paths could not be resolved.\n"
                    f"Examples:\n{unresolved}"
                )

            deferred = next_deferred

        self.stdout.write(self.style.SUCCESS(f"Import complete. Created: {created}, Updated: {updated}"))

    def _get_department_code(self, full_path: str) -> str:
        parts = [part for part in full_path.split("/") if part]
        if len(parts) >= 2:
            return parts[1]
        return ""
