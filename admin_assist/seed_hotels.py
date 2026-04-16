from decimal import Decimal, InvalidOperation
from pathlib import Path

import openpyxl

from admin_assist.models import Hotel, HotelGrade

EXCEL_PATH = Path("/app/admin_assist/hotels.xlsx")

def clean_text(value):
    if value is None:
        return ""
    return str(value).strip()


def clean_price(value):
    if value is None or str(value).strip() == "":
        return Decimal("0.00")

    text = str(value).strip().replace(",", "")
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid price value: {value}")


def main():
    if not EXCEL_PATH.exists():
        raise FileNotFoundError(f"Excel file not found: {EXCEL_PATH}")

    workbook = openpyxl.load_workbook(EXCEL_PATH)
    sheet = workbook.active

    created_hotels = 0
    updated_hotels = 0
    created_grade_links = 0

    for row_index, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        grade = clean_text(row[0])
        authorized_level = clean_text(row[1])
        hotel_name = clean_text(row[2])
        location = clean_text(row[3])
        price_per_night = clean_price(row[4])

        if not hotel_name or not location:
            print(f"Skipping row {row_index}: missing hotel name or location")
            continue

        hotel, hotel_created = Hotel.objects.get_or_create(
            name=hotel_name,
            location=location,
            defaults={
                "price_per_night": price_per_night,
                "is_active": True,
            },
        )

        if hotel_created:
            created_hotels += 1
        else:
            if hotel.price_per_night != price_per_night:
                hotel.price_per_night = price_per_night
                hotel.save(update_fields=["price_per_night"])
                updated_hotels += 1

        if grade:
            _, grade_created = HotelGrade.objects.get_or_create(
                hotel=hotel,
                grade=grade,
                defaults={
                    "authorized_level": authorized_level,
                },
            )

            if not grade_created:
                grade_link = HotelGrade.objects.get(hotel=hotel, grade=grade)
                if grade_link.authorized_level != authorized_level:
                    grade_link.authorized_level = authorized_level
                    grade_link.save(update_fields=["authorized_level"])
            else:
                created_grade_links += 1

    print("Hotel seed complete.")
    print(f"Created hotels: {created_hotels}")
    print(f"Updated hotel prices: {updated_hotels}")
    print(f"Created hotel-grade links: {created_grade_links}")


if __name__ == "__main__":
    main()
