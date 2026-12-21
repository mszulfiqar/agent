"""Coordinate HVAC appointment booking across Google Calendar and Neon."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from availability import check_slot_availability
from calendar_client import CalendarEventError, create_calendar_event, delete_calendar_event
from database import fetch_all, get_db_pool

TIMEZONE = ZoneInfo("Asia/Karachi")
APPOINTMENTS_SCHEMA = "public"
APPOINTMENTS_TABLE = "appointments"
EVENT_ID_COLUMNS = ("google_calendar_event_id", "calendar_event_id", "google_event_id")


class BookingError(RuntimeError):
    """Raised when an appointment cannot be safely booked."""


def _slot_datetime(requested_date: date | str, value: str) -> datetime:
    try:
        day = requested_date if isinstance(requested_date, date) else date.fromisoformat(requested_date)
        parsed = datetime.fromisoformat(f"{day.isoformat()}T{value}")
    except (TypeError, ValueError) as exc:
        raise ValueError("Use a date in YYYY-MM-DD format and a 24-hour slot time.") from exc
    return parsed.replace(tzinfo=TIMEZONE)


def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


async def _appointment_table_metadata() -> dict[str, dict[str, Any]]:
    rows = await fetch_all(
        """
        SELECT column_name, is_nullable, column_default, data_type, udt_name
        FROM information_schema.columns
        WHERE table_schema = $1 AND table_name = $2
        """,
        APPOINTMENTS_SCHEMA,
        APPOINTMENTS_TABLE,
    )
    return {str(row["column_name"]): dict(row) for row in rows}


def _build_appointment_values(
    columns: dict[str, dict[str, Any]],
    *,
    customer_id: UUID,
    customer_address_id: UUID,
    technician_id: UUID,
    start: datetime,
    end: datetime,
    event_id: str,
    appointment_type: str,
    call_id: UUID | None,
    service_details: str,
) -> dict[str, Any]:
    values: dict[str, Any] = {}
    known_values: dict[str, Any] = {
        "customer_id": customer_id,
        "customer_address_id": customer_address_id,
        "assigned_technician_id": technician_id,
        "requested_start": start,
        "requested_end": end,
        "scheduled_start": start,
        "scheduled_end": end,
        "status": "confirmed",
        "calendar_status": "booked",
        "call_id": call_id,
        "service_request_id": service_request_id,
        "appointment_type": appointment_type,
        "service_type": appointment_type,
        "job_type": appointment_type,
        "service_details": service_details.strip(),
    }
    for name, value in known_values.items():
        if name in columns and value is not None:
            values[name] = value

    event_column = next((name for name in EVENT_ID_COLUMNS if name in columns), None)
    if event_column is None:
        raise BookingError(
            "The appointments table has no recognized Google Calendar event ID "
            "column. Add google_calendar_event_id (text) before enabling bookings."
        )
    values[event_column] = event_id

    missing_required = [
        name
        for name, metadata in columns.items()
        if metadata["is_nullable"] == "NO"
        and metadata["column_default"] is None
        and name not in values
        and name != "id"
    ]
    if missing_required:
        raise BookingError(
            "The appointments table has additional required columns that this "
            "booking module does not populate: " + ", ".join(missing_required)
        )
    return values


async def book_appointment(
    *,
    customer_id: UUID | str,
    customer_address_id: UUID | str,
    technician_id: UUID | str,
    calendar_id: str,
    requested_date: date | str,
    slot_start: str,
    slot_end: str,
    appointment_type: str,
    customer_name: str,
    callback_phone: str,
    service_address: str,
    service_details: str = "",
    call_id: UUID | str | None = None,
    service_request_id: UUID | str | None = None,
) -> dict[str, Any]:
    """Book a two-hour HVAC appointment and return its confirmed DB record."""
    allowed_types = {"repair", "maintenance_tune_up", "new_system_estimate"}
    if appointment_type not in allowed_types:
        raise ValueError(f"Unsupported appointment type: {appointment_type}")
    if not customer_name.strip() or not callback_phone.strip() or not service_address.strip():
        raise ValueError("Customer name, callback phone, and service address are required.")
    if not calendar_id or not calendar_id.strip():
        raise ValueError("A technician Google Calendar ID is required.")

    customer_uuid = UUID(str(customer_id))
    address_uuid = UUID(str(customer_address_id))
    technician_uuid = UUID(str(technician_id))
    call_uuid = UUID(str(call_id)) if call_id else None
    request_uuid = UUID(str(service_request_id)) if service_request_id else None

    start = _slot_datetime(requested_date, slot_start)
    end = _slot_datetime(requested_date, slot_end)
    if end - start != timedelta(hours=2):
        raise ValueError("HVAC appointments must use a two-hour arrival window.")

    columns = await _appointment_table_metadata()
    if not columns:
        raise BookingError("Could not find public.appointments in the connected Neon database.")
    values = _build_appointment_values(
        columns,
        customer_id=customer_uuid,
        customer_address_id=address_uuid,
        technician_id=technician_uuid,
        start=start,
        end=end,
        event_id="preflight-event-id",
        appointment_type=appointment_type,
        call_id=call_uuid,
        service_request_id=request_uuid,
        service_details=service_details,
    )

    availability = check_slot_availability(
        calendar_id=calendar_id,
        requested_date=requested_date,
        slot_start=slot_start,
        slot_end=slot_end,
    )
    if not availability["available"]:
        raise BookingError(availability.get("reason") or "That appointment window is unavailable.")

    summary = f"Apex Heating & Air — {appointment_type.replace('_', ' ').title()}"
    description = (
        f"Customer: {customer_name.strip()}\n"
        f"Phone: {callback_phone.strip()}\n"
        f"Service: {appointment_type}\n"
        f"Details: {service_details.strip()}\n"
        f"Neon customer ID: {customer_uuid}"
    )
    event = create_calendar_event(
        calendar_id=calendar_id,
        start=start,
        end=end,
        summary=summary,
        description=description,
        location=service_address.strip(),
    )
    event_id = str(event["id"])

    values = _build_appointment_values(
        columns,
        customer_id=customer_uuid,
        customer_address_id=address_uuid,
        technician_id=technician_uuid,
        start=start,
        end=end,
        event_id=event_id,
        appointment_type=appointment_type,
        call_id=call_uuid,
        service_request_id=request_uuid,
        service_details=service_details,
    )

    column_names = list(values)
    quoted_columns = ", ".join(_quote_identifier(name) for name in column_names)
    enum_types = {"status": "appointment_status", "calendar_status": "calendar_booking_status"}
    placeholders = []
    for index, name in enumerate(column_names, start=1):
        placeholder = f"${index}"
        enum_type = enum_types.get(name)
        if enum_type and columns[name]["udt_name"] == enum_type:
            placeholder += f"::{_quote_identifier(APPOINTMENTS_SCHEMA)}.{_quote_identifier(enum_type)}"
        placeholders.append(placeholder)
    query = (
        f"INSERT INTO {_quote_identifier(APPOINTMENTS_SCHEMA)}."
        f"{_quote_identifier(APPOINTMENTS_TABLE)} ({quoted_columns}) "
        f"VALUES ({', '.join(placeholders)}) RETURNING *"
    )

    try:
        pool = await get_db_pool()
        async with pool.acquire() as connection:
            row = await connection.fetchrow(query, *(values[name] for name in column_names))
        if row is None:
            raise BookingError("Neon did not return the saved appointment.")
    except Exception as database_error:
        try:
            delete_calendar_event(calendar_id, event_id)
        except Exception as cleanup_error:
            raise BookingError(
                "The Neon appointment save failed and Google Calendar event cleanup "
                f"also failed. Calendar event ID: {event_id}. Database error: "
                f"{database_error}. Cleanup error: {cleanup_error}"
            ) from database_error
        raise BookingError(
            "The appointment could not be saved in Neon; the calendar event was "
            f"removed. Database error: {database_error}"
        ) from database_error

    return {
        "confirmed": True,
        "appointment": dict(row),
        "calendar_event_id": event_id,
        "calendar_event_url": event.get("htmlLink"),
        "message": "Appointment saved in Google Calendar and Neon.",
    }


__all__ = ["BookingError", "book_appointment"]
