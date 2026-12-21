"""Run and clean up a real end-to-end booking integration test.

Run from the repository root:
    $env:PYTHONPATH = "src"
    uv run python test_booking_integration.py

Uses only the dedicated Booking Test seed customer and its AI BOOKING TEST
address. It creates a temporary Google Calendar event and Neon appointment,
verifies both, then deletes both.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from booking import book_appointment
from calendar_client import delete_calendar_event
from database import close_db_pool, execute, fetch_one

TEST_PHONE = "+1-555-010-0199"
TEST_ADDRESS_LABEL = "AI BOOKING TEST"
TIMEZONE = ZoneInfo("Asia/Karachi")


async def main() -> None:
    event_id = None
    appointment_id = None
    calendar_id = None

    try:
        seed = await fetch_one(
            """
            SELECT
                c.id AS customer_id,
                c.first_name,
                c.last_name,
                c.phone,
                a.id AS address_id,
                a.address_line1,
                a.address_line2,
                a.city,
                a.state,
                a.postal_code,
                a.country,
                t.id AS technician_id,
                t.first_name AS technician_first_name,
                t.last_name AS technician_last_name,
                t.google_calendar_id
            FROM public.customers c
            JOIN public.customer_addresses a ON a.customer_id = c.id
            JOIN public.technicians t ON t.is_active = TRUE
            WHERE c.phone = $1
              AND a.label = $2
              AND a.is_active = TRUE
            ORDER BY t.created_at ASC
            LIMIT 1
            """,
            TEST_PHONE,
            TEST_ADDRESS_LABEL,
        )
        if seed is None:
            raise RuntimeError(
                "Seed customer/address or active technician not found. "
                "Run seed_booking_test.py first."
            )

        address_parts = [
            seed["address_line1"],
            seed["address_line2"],
            f'{seed["city"]}, {seed["state"]} {seed["postal_code"]}',
            seed["country"],
        ]
        service_address = ", ".join(part for part in address_parts if part)
        customer_name = f'{seed["first_name"]} {seed["last_name"]}'
        calendar_id = seed["google_calendar_id"]

        tomorrow = datetime.now(TIMEZONE).date() + timedelta(days=1)
        print(f"Testing repair booking for {tomorrow.isoformat()} at 08:00–10:00.")
        print("Rechecking Alex's live Google Calendar availability...")

        result = await book_appointment(
            customer_id=seed["customer_id"],
            customer_address_id=seed["address_id"],
            technician_id=seed["technician_id"],
            calendar_id=calendar_id,
            requested_date=tomorrow,
            slot_start="08:00",
            slot_end="10:00",
            appointment_type="repair",
            customer_name=customer_name,
            callback_phone=seed["phone"],
            service_address=service_address,
            service_details=(
                "AUTOMATED INTEGRATION TEST ONLY — temporary booking; "
                "no customer visit should take place."
            ),
        )

        if not result.get("confirmed"):
            raise RuntimeError("Booking function did not return confirmed=True.")

        event_id = result["calendar_event_id"]
        appointment = result["appointment"]
        appointment_id = appointment["id"]

        saved = await fetch_one(
            """
            SELECT id, status::text AS status, calendar_status::text AS calendar_status,
                   google_calendar_event_id, appointment_type
            FROM public.appointments
            WHERE id = $1
            """,
            appointment_id,
        )
        if saved is None:
            raise RuntimeError("Calendar event was created, but Neon appointment was not found.")
        if saved["google_calendar_event_id"] != event_id:
            raise RuntimeError("Neon event ID does not match the Google Calendar event ID.")

        print("\nBOOKING TEST PASSED")
        print(f"Neon appointment ID: {appointment_id}")
        print(f"Appointment status: {saved['status']}")
        print(f"Calendar status: {saved['calendar_status']}")
        print(f"Appointment type: {saved['appointment_type']}")
        print(f"Google Calendar event ID: {event_id}")
        if result.get("calendar_event_url"):
            print(f"Calendar event URL: {result['calendar_event_url']}")
        print("\nBoth systems saved the booking successfully.")

        print("\nCleaning up temporary test data...")
        delete_calendar_event(calendar_id, event_id)
        event_id = None
        await execute(
            "DELETE FROM public.appointments WHERE id = $1",
            appointment_id,
        )
        appointment_id = None
        print("Temporary Calendar event deleted.")
        print("Temporary Neon appointment deleted.")
        print("Seed customer and address were kept for reuse.")
        print("\nCLEANUP PASSED")

    except Exception:
        if event_id and calendar_id:
            print(
                "\nWARNING: A temporary Calendar event may remain. "
                f"Event ID: {event_id}"
            )
        if appointment_id:
            print(
                "WARNING: A temporary Neon appointment may remain. "
                f"Appointment ID: {appointment_id}"
            )
        raise
    finally:
        await close_db_pool()


if __name__ == "__main__":
    asyncio.run(main())
