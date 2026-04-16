from transport.models import (
    TransportDestination,
    TransportFuelSetting,
    TransportSetting,
    TransportRouteDistance,
)

from decimal import Decimal


def run():

    # ===============================
    # 1. DESTINATIONS
    # ===============================
    destinations = [
        ("Chitipa", "NORTHERN"),
        ("Karonga", "NORTHERN"),
        ("Likoma", "NORTHERN"),
        ("Mzimba", "NORTHERN"),
        ("Nkhata Bay", "NORTHERN"),
        ("Rumphi", "NORTHERN"),
        ("Mzuzu", "NORTHERN"),

        ("Dedza", "CENTRAL"),
        ("Dowa", "CENTRAL"),
        ("Kasungu", "CENTRAL"),
        ("Lilongwe", "CENTRAL"),
        ("Mchinji", "CENTRAL"),
        ("Nkhotakota", "CENTRAL"),
        ("Ntcheu", "CENTRAL"),
        ("Ntchisi", "CENTRAL"),
        ("Salima", "CENTRAL"),

        ("Balaka", "SOUTHERN"),
        ("Blantyre", "SOUTHERN"),
        ("Chikwawa", "SOUTHERN"),
        ("Chiradzulu", "SOUTHERN"),
        ("Machinga", "SOUTHERN"),
        ("Mangochi", "SOUTHERN"),
        ("Mwanza", "SOUTHERN"),
        ("Mulanje", "SOUTHERN"),
        ("Neno", "SOUTHERN"),
        ("Nsanje", "SOUTHERN"),
        ("Phalombe", "SOUTHERN"),
        ("Thyolo", "SOUTHERN"),
        ("Zomba", "SOUTHERN"),
        ("Outside Malawi", "SOUTHERN"),
    ]

    dest_map = {}

    for name, region in destinations:
        obj, _ = TransportDestination.objects.get_or_create(
            name=name,
            defaults={
                "region": region,
                "is_active": True,
                "allows_manual_distance": name == "Outside Malawi",
            },
        )

        if obj.region != region:
            obj.region = region
        obj.is_active = True
        obj.allows_manual_distance = (name == "Outside Malawi")
        obj.save(update_fields=["region", "is_active", "allows_manual_distance"])

        dest_map[name] = obj

    print("Destinations seeded")


    # ===============================
    # 2. FUEL SETTINGS
    # ===============================
    TransportFuelSetting.objects.update_or_create(
        fuel_type="PETROL",
        defaults={"litres_per_km": Decimal("8.5057")}
    )

    TransportFuelSetting.objects.update_or_create(
        fuel_type="DIESEL",
        defaults={"litres_per_km": Decimal("7.4747")}
    )

    print("Fuel settings seeded")


    # ===============================
    # 3. SYSTEM SETTINGS
    # ===============================
    TransportSetting.objects.update_or_create(
        key="MAX_PASSENGERS_PER_VEHICLE",
        defaults={"value": "3", "description": "Passengers per pool vehicle"}
    )

    print("Transport settings seeded")


    # ===============================
    # 4. DISTANCES (FROM HUBS)
    # ===============================
    distance_data = {
        "Chitipa": ("NORTHERN", 691, 1000, 314),
        "Karonga": ("NORTHERN", 590, 899, 226),
        "Mzimba": ("NORTHERN", 278, 587, 117),
        "Nkhata Bay": ("NORTHERN", 413, 722, 47),
        "Rumphi": ("NORTHERN", 432, 741, 68),

        "Dedza": ("CENTRAL", 84, 229, 450),
        "Dowa": ("CENTRAL", 53, 365, 345),
        "Kasungu": ("CENTRAL", 127, 439, 240),
        "Lilongwe": ("CENTRAL", 0, 311, 367),
        "Mchinji": ("CENTRAL", 109, 421, 516),
        "Nkhotakota": ("CENTRAL", 200, 511, 234),
        "Ntcheu": ("CENTRAL", 158, 154, 525),
        "Ntchisi": ("CENTRAL", 90, 402, 290),
        "Salima": ("CENTRAL", 103, 269, 309),

        "Balaka": ("SOUTHERN", 201, 127, 568),
        "Blantyre": ("SOUTHERN", 311, 0, 598),
        "Chikwawa": ("SOUTHERN", 359, 54, 653),
        "Chiradzulu": ("SOUTHERN", 330, 20, 620),
        "Machinga": ("SOUTHERN", 250, 100, 614),
        "Mangochi": ("SOUTHERN", 245, 191, 612),
        "Mwanza": ("SOUTHERN", 300, 104, 665),
        "Mulanje": ("SOUTHERN", 378, 66, 742),
        "Neno": ("SOUTHERN", 280, 75, 645),
        "Nsanje": ("SOUTHERN", 488, 183, 752),
        "Phalombe": ("SOUTHERN", 390, 80, 750),
        "Thyolo": ("SOUTHERN", 358, 47, 622),
        "Zomba": ("SOUTHERN", 286, 65, 650),
    }

    hubs = ["Lilongwe", "Blantyre", "Mzuzu"]

    for district, (_, lil, blantyre, mzuzu) in distance_data.items():

        if district == "Likoma":
            continue  # ferry only

        to_dest = dest_map.get(district)

        if not to_dest:
            continue

        hub_values = {
            "Lilongwe": lil,
            "Blantyre": blantyre,
            "Mzuzu": mzuzu,
        }

        for hub_name, distance in hub_values.items():

            if isinstance(distance, str):
                continue

            from_dest = dest_map.get(hub_name)
            if not from_dest:
                continue

            TransportRouteDistance.objects.update_or_create(
                from_destination=from_dest,
                to_destination=to_dest,
                defaults={"distance_km": Decimal(str(distance))}
            )

    print("Distances seeded successfully")


run()
