from transport.models import TransportGrade


def run():
    created = 0
    updated = 0

    for i in range(1, 11):
        name = f"M{i}"
        obj, was_created = TransportGrade.objects.update_or_create(
            name=name,
            defaults={"is_active": True},
        )
        if was_created:
            created += 1
        else:
            updated += 1

    print(f"Grades created: {created}")
    print(f"Grades updated: {updated}")


run()
