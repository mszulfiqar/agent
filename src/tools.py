
import re

from company_config import COMPANY_CONFIG


def get_business_info() -> str:
    """
    Return the HVAC company's static business information.
    """

    cfg = COMPANY_CONFIG
    hrs = cfg["hours"]
    sa = cfg["service_area"]
    eq = cfg["equipment"]
    pr = cfg["pricing"]

    return (
        f"Company: {cfg['company_name']}; "
        f"Agent: {cfg['agent_name']}; "
        f"Callback Number: {cfg['callback_display_number']}; "
        f"Regular Hours: {hrs['regular']}; "
        f"Sunday/After-Hours: {hrs['sunday']}; "
        f"After-Hours Cutoff: {hrs['after_hours_cutoff']}; "
        f"Service Area: {sa['description']} "
        f"(ZIPs: {', '.join(sa['covered_zips'])}); "
        f"Systems Supported: {', '.join(eq['systems_supported'])}; "
        f"Brands Serviced: {eq['brands_serviced']}; "
        f"Commercial Policy: {eq['commercial_policy']}; "
        f"Diagnostic Fee: {pr['diagnostic_fee']} "
        f"({pr['diagnostic_policy']}); "
        f"After-Hours Fee: {pr['after_hours_fee']} "
        f"({pr['after_hours_policy']}); "
        f"Tune-Up Special: {pr['tune_up_special']}; "
        f"New System Estimate: {pr['new_system_estimate']}."
    )


def check_service_area(zip_code: str) -> str:
    """
    Validate a ZIP code and check the company's service area.
    """

    clean_zip = str(zip_code).strip()

    if not re.fullmatch(r"\d{5}", clean_zip):
        return (
            "INVALID_ZIP: Please ask the customer "
            "for a valid five-digit ZIP code."
        )

    service_area = COMPANY_CONFIG["service_area"]

    if clean_zip in service_area["covered_zips"]:
        return (
            f"IN_AREA: ZIP {clean_zip} is within "
            f"{service_area['description']}. "
            "You can use check_slots to find available "
            "two-hour arrival windows."
        )

    return (
        "OUT_OF_AREA: "
        f"{service_area['out_of_area_response']}"
    )


def flag_human_handoff(
    reason: str,
    urgency: str = "general_dispatcher",
) -> str:
    """
    Flag a human follow-up request.

    This function does not:
    - Transfer the phone call.
    - Contact a technician.
    - Send an SMS.
    - Write directly to Neon.

    The agent should use log_call through n8n MCP
    to persist the follow-up request.
    """

    reason = str(reason).strip()

    if not reason:
        return (
            "HANDOFF_ERROR: A reason is required "
            "to request human assistance."
        )

    urgency = str(urgency).strip().lower()

    allowed_urgencies = {
        "general_dispatcher",
        "urgent",
        "emergency",
    }

    if urgency not in allowed_urgencies:
        urgency = "general_dispatcher"

    return (
        "HUMAN_HANDOFF_REQUIRED: "
        f"Urgency={urgency}; "
        f"Reason={reason}. "
        "Human follow-up is required. "
        "No phone transfer has been performed. "
        "No technician has been contacted by this tool. "
        "Use get_oncall if on-call details are needed. "
        "Use log_call to record this handoff request "
        "with follow_up_required=true."
    )
