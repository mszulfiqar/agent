"""Local business-information and safety helpers for the Apex Heating & Air agent.

Database and Google Calendar operations will be implemented in the backend
and exposed through LiveKit function tools once those integrations are ready.
"""

import re

from company_config import COMPANY_CONFIG


def get_business_info() -> str:
    """Return confirmed business information and customer-facing pricing."""

    cfg = COMPANY_CONFIG
    hours = cfg["hours"]
    service_area = cfg["service_area"]
    equipment = cfg["equipment"]
    pricing = cfg["pricing"]
    booking = cfg["booking"]

    tune_up_price = pricing["tune_up_special"]
    diagnostic_fee = pricing["diagnostic_fee"]
    diagnostic_policy = pricing["diagnostic_policy"]
    windows = ", ".join(slot["label"] for slot in booking["normal_slots"])

    return (
        f"Company: {cfg['company_name']}. "
        f"Agent: {cfg['agent_name']}. "
        f"Callback number: {cfg['callback_display_number']}. "
        f"Business hours: {hours['regular']}. "
        f"Sunday: {hours['sunday']}. "
        f"Service area: {service_area['description']}. "
        f"Supported systems: {', '.join(equipment['systems_supported'])}. "
        f"Brands serviced: {equipment['brands_serviced']}. "
        f"Commercial service: {equipment['commercial_policy']}. "
        f"Repair diagnostic fee: ${diagnostic_fee}. "
        f"Diagnostic policy: {diagnostic_policy} "
        f"Tune-up pricing: {tune_up_price} "
        f"Normal appointment arrival windows: {windows}. "
        "Do not quote an estimate fee or an after-hours fee because neither "
        "has been confirmed."
    )


def check_service_area(zip_code: str) -> str:
    """Validate a five-digit ZIP code and check the configured service area."""

    clean_zip = str(zip_code).strip()

    if not re.fullmatch(r"\d{5}", clean_zip):
        return "INVALID_ZIP: Ask the customer for a valid five-digit ZIP code."

    service_area = COMPANY_CONFIG["service_area"]

    if clean_zip in service_area["covered_zips"]:
        return (
            f"IN_AREA: ZIP {clean_zip} is within "
            f"{service_area['description']}. "
            "Continue with the appropriate appointment availability check."
        )

    return f"OUT_OF_AREA: {service_area['out_of_area_response']}"


def flag_human_handoff(
    reason: str,
    urgency: str = "general_dispatcher",
) -> str:
    """Flag a situation for human follow-up; this does not transfer the call."""

    clean_reason = str(reason).strip()

    if not clean_reason:
        return "HANDOFF_ERROR: A reason is required to request human assistance."

    clean_urgency = str(urgency).strip().lower()
    allowed_urgencies = {"general_dispatcher", "urgent", "emergency"}

    if clean_urgency not in allowed_urgencies:
        clean_urgency = "general_dispatcher"

    return (
        "HUMAN_HANDOFF_REQUIRED: "
        f"Urgency={clean_urgency}; Reason={clean_reason}. "
        "This tool only flags the need for human follow-up. "
        "No phone transfer, technician contact, SMS, or database write "
        "has been performed."
    )
