"""LiveKit-facing tools for Apex Heating & Air.

These functions validate caller input and coordinate the tested Neon and
Google Calendar backend modules. LiveKit decorators belong in agent.py.
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

from company_config import COMPANY_CONFIG
from src.availability import get_available_slots
from src.booking import book_appointment
from src.call_logs import flag_call_handoff
from src.customers import (
    add_customer_address,
    create_customer,
    find_customer,
    get_customer_addresses,
    update_customer,
)
from src.database import fetch_one


def _json(data: Any) -> str:
    """Return readable JSON for the voice agent."""
    return json.dumps(data, default=str, ensure_ascii=False)


def _address_text(address: dict[str, Any]) -> str:
    parts = [
        address.get("address_line1"),
        address.get("address_line2"),
        address.get("city"),
        address.get("state"),
        address.get("postal_code"),
        address.get("country"),
    ]
    return ", ".join(str(part).strip() for part in parts if part and str(part).strip())


def get_business_info() -> str:
    """Return confirmed business information and customer-facing pricing."""
    cfg = COMPANY_CONFIG
    hours = cfg["hours"]
    service_area = cfg["service_area"]
    equipment = cfg["equipment"]
    pricing = cfg["pricing"]
    booking = cfg["booking"]

    windows = ", ".join(slot["label"] for slot in booking["normal_slots"])
    return (
        f"Company: {cfg['company_name']}. Agent: {cfg['agent_name']}. "
        f"Callback number: {cfg['callback_display_number']}. "
        f"Business hours: {hours['regular']}. Sunday: {hours['sunday']}. "
        f"Service area: {service_area['description']}. "
        f"Supported systems: {', '.join(equipment['systems_supported'])}. "
        f"Brands serviced: {equipment['brands_serviced']}. "
        f"Commercial service: {equipment['commercial_policy']}. "
        f"Repair diagnostic fee: ${pricing['diagnostic_fee']}. "
        f"Diagnostic policy: {pricing['diagnostic_policy']} "
        f"Tune-up pricing: {pricing['tune_up_special']} "
        f"Normal appointment arrival windows: {windows}. "
        "Replacement estimate pricing has not been confirmed; do not quote a fee."
    )


def check_service_area(zip_code: str) -> str:
    """Check whether a five-digit ZIP code is in the configured service area."""
    clean_zip = str(zip_code).strip()
    if not re.fullmatch(r"\d{5}", clean_zip):
        return "INVALID_ZIP: Ask the customer for a valid five-digit ZIP code."

    service_area = COMPANY_CONFIG["service_area"]
    if clean_zip in service_area["covered_zips"]:
        return (
            f"IN_AREA: ZIP {clean_zip} is within {service_area['description']}. "
            "Continue with customer details and appointment availability."
        )
    return f"OUT_OF_AREA: {service_area['out_of_area_response']}"


async def lookup_customer(phone: str) -> str:
    """Find a customer by phone and return their active service addresses."""
    clean_phone = str(phone).strip()
    if not clean_phone:
        return "CUSTOMER_LOOKUP_ERROR: A callback phone number is required."

    customer = await find_customer(clean_phone)
    if customer is None:
        return (
            "CUSTOMER_NOT_FOUND: No customer matches that phone number. "
            "Collect their name and service address, then use create_or_update_customer."
        )

    addresses = await get_customer_addresses(customer["id"])
    return _json(
        {
            "found": True,
            "customer": customer,
            "addresses": [
                {**address, "formatted_address": _address_text(address)}
                for address in addresses
            ],
            "instruction": (
                "Confirm the customer's identity and ask which active service address "
                "they want to use. Reuse an existing address when it matches."
            ),
        }
    )


async def create_or_update_customer(
    first_name: str,
    last_name: str,
    phone: str,
    email: str = "",
    address_line1: str = "",
    city: str = "",
    state: str = "",
    postal_code: str = "",
    address_line2: str = "",
    customer_id: str = "",
    address_id: str = "",
) -> str:
    """Create/update a customer and optionally add a service address."""
    try:
        if customer_id.strip():
            customer = await update_customer(
                customer_id=customer_id,
                first_name=first_name or None,
                last_name=last_name or None,
                phone=phone or None,
                email=email or None,
            )
            if customer is None:
                return "CUSTOMER_ERROR: The supplied customer ID was not found."
        else:
            customer = await create_customer(
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                email=email or None,
            )

        address = None
        address_fields = (address_line1, city, state, postal_code)
        if any(str(value).strip() for value in address_fields):
            if not all(str(value).strip() for value in address_fields):
                return (
                    "ADDRESS_INCOMPLETE: Customer details were saved, but the address "
                    "was not. Street, city, state, and ZIP are all required."
                )

            existing_addresses = await get_customer_addresses(customer["id"])
            normalized = (
                address_line1.strip().casefold(),
                city.strip().casefold(),
                state.strip().casefold(),
                postal_code.strip(),
            )
            matching = next(
                (
                    item for item in existing_addresses
                    if (
                        str(item["address_line1"]).strip().casefold(),
                        str(item["city"]).strip().casefold(),
                        str(item["state"]).strip().casefold(),
                        str(item["postal_code"]).strip(),
                    ) == normalized
                ),
                None,
            )

            if address_id.strip():
                from src.customers import update_customer_address

                address = await update_customer_address(
                    address_id=address_id,
                    address_line1=address_line1,
                    address_line2=address_line2 or None,
                    city=city,
                    state=state,
                    postal_code=postal_code,
                )
                if address is None:
                    return "ADDRESS_ERROR: The supplied address ID was not found or is inactive."
            elif matching:
                address = matching
            else:
                address = await add_customer_address(
                    customer_id=customer["id"],
                    address_line1=address_line1,
                    address_line2=address_line2 or None,
                    city=city,
                    state=state,
                    postal_code=postal_code,
                )

        return _json(
            {
                "saved": True,
                "customer": customer,
                "address": (
                    {**address, "formatted_address": _address_text(address)}
                    if address else None
                ),
                "instruction": (
                    "Use the returned customer ID and address ID for availability "
                    "and booking. If no address was returned, collect and save one."
                ),
            }
        )
    except (ValueError, RuntimeError) as exc:
        return f"CUSTOMER_SAVE_ERROR: {exc}"


async def check_availability(requested_date: str) -> str:
    """Return currently available two-hour windows from the active technician's calendar."""
    try:
        day = date.fromisoformat(requested_date)
    except (TypeError, ValueError):
        return "AVAILABILITY_ERROR: Use a date in YYYY-MM-DD format."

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
        return "AVAILABILITY_ERROR: No active technician is configured."

    try:
        slots = get_available_slots(
            calendar_id=technician["google_calendar_id"],
            requested_date=day,
        )
    except Exception as exc:
        return f"AVAILABILITY_ERROR: Calendar availability could not be checked: {exc}"

    return _json(
        {
            "date": day.isoformat(),
            "technician": f"{technician['first_name']} {technician['last_name']}",
            "available": bool(slots),
            "slots": slots,
            "instruction": (
                "Offer only the returned windows. If no windows are returned, ask "
                "whether the caller wants another date. Do not invent availability."
            ),
        }
    )


async def book_customer_appointment(
    customer_id: str,
    customer_address_id: str,
    requested_date: str,
    slot_start: str,
    slot_end: str,
    appointment_type: str,
    service_details: str = "",
    call_id: str = "",
) -> str:
    """Recheck availability and book a repair, tune-up, or estimate appointment."""
    allowed_types = {"repair", "maintenance_tune_up", "new_system_estimate"}
    if appointment_type not in allowed_types:
        return "BOOKING_ERROR: Appointment type must be repair, maintenance_tune_up, or new_system_estimate."

    try:
        customer = await fetch_one(
            """
            SELECT id, first_name, last_name, phone
            FROM public.customers
            WHERE id = $1::uuid
            """,
            customer_id,
        )
        if customer is None:
            return "BOOKING_ERROR: Customer was not found. Look up or save the customer first."

        address = await fetch_one(
            """
            SELECT id, customer_id, address_line1, address_line2,
                   city, state, postal_code, country, is_active
            FROM public.customer_addresses
            WHERE id = $1::uuid AND customer_id = $2::uuid AND is_active = TRUE
            """,
            customer_address_id,
            customer_id,
        )
        if address is None:
            return "BOOKING_ERROR: The selected active service address was not found for this customer."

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
            return "BOOKING_ERROR: No active technician is configured."

        result = await book_appointment(
            customer_id=customer["id"],
            customer_address_id=address["id"],
            technician_id=technician["id"],
            calendar_id=technician["google_calendar_id"],
            requested_date=requested_date,
            slot_start=slot_start,
            slot_end=slot_end,
            appointment_type=appointment_type,
            customer_name=f"{customer['first_name']} {customer['last_name']}",
            callback_phone=customer["phone"],
            service_address=_address_text(dict(address)),
            service_details=service_details,
            call_id=call_id or None,
        )
        return _json(
            {
                "confirmed": True,
                "appointment_id": result["appointment"]["id"],
                "appointment_type": appointment_type,
                "date": requested_date,
                "slot": f"{slot_start}–{slot_end}",
                "technician": f"{technician['first_name']} {technician['last_name']}",
                "calendar_event_url": result.get("calendar_event_url"),
                "message": (
                    "The appointment is confirmed. Google Calendar and Neon both "
                    "saved the booking successfully."
                ),
            }
        )
    except Exception as exc:
        return f"BOOKING_FAILED: The appointment was not confirmed. {exc}"


async def flag_human_handoff(
    reason: str,
    urgency: str = "general_dispatcher",
    call_id: str = "",
) -> str:
    """Flag a situation for human follow-up and save it to the active call log."""
    clean_reason = str(reason).strip()
    if not clean_reason:
        return "HANDOFF_ERROR: A reason is required to request human assistance."

    clean_urgency = str(urgency).strip().lower()
    if clean_urgency not in {"general_dispatcher", "urgent", "emergency"}:
        clean_urgency = "general_dispatcher"

    if not call_id.strip():
        return (
            "HUMAN_HANDOFF_REQUIRED: "
            f"Urgency={clean_urgency}; Reason={clean_reason}. "
            "The need for human follow-up is identified, but no active call-log "
            "ID was supplied, so the handoff could not be saved to Neon. "
            "No live transfer was performed."
        )

    try:
        await flag_call_handoff(call_id, reason=f"{clean_urgency}: {clean_reason}")
    except Exception as exc:
        return f"HANDOFF_SAVE_ERROR: Human follow-up was requested but could not be saved: {exc}"

    return (
        "HUMAN_HANDOFF_SAVED: The request for human follow-up was saved. "
        "No live phone transfer was performed."
    )


__all__ = [
    "book_customer_appointment",
    "check_availability",
    "check_service_area",
    "create_or_update_customer",
    "flag_human_handoff",
    "get_business_info",
    "lookup_customer",
]
