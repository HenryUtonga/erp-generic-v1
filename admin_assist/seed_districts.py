from admin_assist.models import District


DISTRICTS = [
    "Balaka",
    "Blantyre",
    "Chikwawa",
    "Chiradzulu",
    "Chitipa",
    "Dedza",
    "Dowa",
    "Karonga",
    "Kasungu",
    "Likoma",
    "Lilongwe",
    "Machinga",
    "Mangochi",
    "Mchinji",
    "Mulanje",
    "Mwanza",
    "Mzimba",
    "Neno",
    "Nkhata Bay",
    "Nkhotakota",
    "Nsanje",
    "Ntcheu",
    "Ntchisi",
    "Phalombe",
    "Rumphi",
    "Salima",
    "Thyolo",
    "Zomba",
]


def main():
    created = 0

    for name in DISTRICTS:
        _, was_created = District.objects.get_or_create(
            name=name,
            defaults={"is_active": True},
        )
        if was_created:
            created += 1

    print("District seed complete.")
    print(f"Created districts: {created}")
    print(f"Total districts: {District.objects.count()}")


if __name__ == "__main__":
    main()
