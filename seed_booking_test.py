"""Create/reuse an isolated demo customer and show Alex's next-day slots.

Run from the repository root:
    $env:PYTHONPATH = "src"
    uv run python seed_booking_test.py

The customer uses a reserved demo phone number and a clearly labelled
fictional Dallas address. This script does not create an appointment or
Google Calendar event.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from availability import get_available_slots
from src.customers import add_customer_address, create_customer, get_customer_addresses
from src.database import close_db_pool, fetch_one

TEST_PHONE = "+1-555-010-0199"
TEST_ADDRESS_LABEL = "AI BOOKING TEST"
TEST_ADDRESS_LINE = "100 Demo Test Street"
TEST_CITY = "Dallas"
TEST_STATE = "TX"
TEST_POSTAL_CODE = "75201"


async def main() -> None:
    try:
        customer = await create_customer(
            first_name="Booking",
            last_name="Test",
            phone=TEST_PHONE,
            email="booking-test@example.invalid",
            notes="SEED DATA ONLY — safe to remove after the booking integration test.",
        )

        addresses = await get_customer_addresses(customer["id"])
        address = next(
            (item for item in addresses if item.get("label") == TEST_ADDRESS_LABEL),
            None,
        )
        if address is None:
            address = await add_customer_address(
                customer_id=customer["id"],
                label=TEST_ADDRESS_LABEL,
                address_line1=TEST_ADDRESS_LINE,
                city=TEST_CITY,
                state=TEST_STATE,
                postal_code=TEST_POSTAL_CODE,
                country="USA",
                is_default=not addresses,
            )

        technician = await fetch_one(
            """
            SELECT id, first_name, last_name, google_calendar_id
            FROM public.technicians
            WHERE is_active = TRUE
            ORDER BY created_at ASC
            LIMIT 1
            """
        )
        if technician is None:
            raise RuntimeError("No active technician found in Neon.")

        tomorrow = datetime.now(ZoneInfo("Asia/Karachi")).date() + timedelta(days=1)
        slots = get_available_slots(technician["google_calendar_id"], tomorrow)

        print("Seed customer ready.")
        print(f"Customer ID: {customer['id']}")
        print(f"Customer: {customer['first_name']} {customer['last_name']}")
        print(f"Phone: {customer['phone']}")
        print(f"Address ID: {address['id']}")
        print(
            "Address: "
            f"{address['address_line1']}, {address['city']}, "
            f"{address['state']} {address['postal_code']}"
        )
        print(f"Technician ID: {technician['id']}")
        print(f"Technician: {technician['first_name']} {technician['last_name']}")
        print(f"Date checked: {tomorrow.isoformat()} (Asia/Karachi)")
        print("Available slots:")
        if slots:
            for slot in slots:
                print(f"  {slot['start'][11:16]}–{slot['end'][11:16]}")
        else:
            print("  No available slots found.")
        print("\nNo appointment or Calendar event was created.")
    finally:
        await close_db_pool()


if __name__ == "__main__":
    asyncio.run(main())
