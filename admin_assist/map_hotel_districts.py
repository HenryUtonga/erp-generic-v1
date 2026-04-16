from admin_assist.models import District, Hotel


ALIASES = {
    "Nkhata-bay": "Nkhata Bay",
    "Nkhatabay": "Nkhata Bay",
    "Nkhatabay": "Nkhata Bay",
    "Mponela": "Dowa",
    "Mzuzu": "Mzimba",

}


def normalize_location(value):
    text = (value or "").strip()
    if text in ALIASES:
        return ALIASES[text]
    return text


def main():
    mapped = 0
    missing = []

    for hotel in Hotel.objects.all().order_by("location", "name"):
        district_name = normalize_location(hotel.location)

        try:
            district = District.objects.get(name=district_name)
        except District.DoesNotExist:
            missing.append((hotel.name, hotel.location))
            continue

        hotel.district = district
        hotel.save(update_fields=["district"])
        mapped += 1

    print("Hotel district mapping complete.")
    print(f"Mapped hotels: {mapped}")

    if missing:
        print("Unmatched hotel locations:")
        for hotel_name, location in missing:
            print(f"- {hotel_name}: {location}")
    else:
        print("All hotel locations matched successfully.")


if __name__ == "__main__":
    main()
