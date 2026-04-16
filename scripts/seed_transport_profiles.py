from django.contrib.auth import get_user_model
from transport.models import TransportEmployeeProfile

User = get_user_model()


def run():
    created = 0
    existing = 0

    users = User.objects.filter(is_active=True).order_by("first_name", "last_name", "username")

    for user in users:
        obj, was_created = TransportEmployeeProfile.objects.get_or_create(
            user=user,
            defaults={
                "is_active": True,
            },
        )
        if was_created:
            created += 1
        else:
            existing += 1

    print(f"Profiles created: {created}")
    print(f"Profiles already existing: {existing}")


run()
