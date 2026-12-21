"""Central business configuration for the Apex Heating & Air voice agent.

This file is the source of truth for business facts, pricing, intake rules,
and booking policy. Keep legacy keys used by the current agent until its
prompt and tool integrations are migrated.
"""

COMPANY_CONFIG = {
    "company_name": "Apex Heating & Air",
    "agent_name": "Alex",
    "callback_display_number": "555-019-2834",
    "transfer_number": "+15550199999",

    "hours": {
        "timezone": "Asia/Karachi",
        "regular": "8:00 AM to 5:00 PM, Monday through Saturday",
        "sunday": "Closed",
        "open_time": "08:00",
        "close_time": "17:00",
        "working_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
        "after_hours_cutoff": "after 5:00 PM Monday through Saturday, or anytime on Sunday",
    },

    "pricing": {
        "diagnostic_fee": 89,
        "diagnostic_policy": (
            "The diagnostic visit costs $89. If the customer approves a qualifying "
            "repair, waive the diagnostic fee immediately. If the customer declines "
            "the repair, the $89 diagnostic fee remains payable."
        ),
        "after_hours_fee": None,
        "after_hours_policy": "No after-hours or Sunday fee has been confirmed. Do not quote one.",
        "tune_up_first_system": 99,
        "tune_up_additional_system": 69,
        "tune_up_special": "$99 for the first system and $69 for each additional system.",
        "tune_up_policy": (
            "Heating and AC tune-ups use the same pricing: $99 for the first system "
            "and $69 for each additional system. Quote only after confirming that "
            "the system is operating normally."
        ),
        "new_system_estimate": None,
        "warranty_callback_fee": None,
    },

    "service_area": {
        "description": "Greater Dallas and surrounding service area",
        "covered_zips": [
            "75001", "75002", "75006", "75007", "75019",
            "75023", "75024", "75025", "75034", "75035",
            "75201", "75204", "75205", "75206", "75214",
        ],
        "out_of_area_response": (
            "That ZIP code is outside our current service area. I can pass your "
            "details to the team for review."
        ),
    },

    "equipment": {
        "services_residential": True,
        "services_commercial": False,
        "commercial_policy": "We specialize in residential heating and cooling systems and do not currently service commercial buildings.",
        "systems_supported": [
            "central air conditioners",
            "gas and electric furnaces",
            "heat pumps",
            "ductless mini-splits",
            "smart thermostats",
        ],
        "brands_serviced": "Major residential brands, including Trane, Carrier, Lennox, Goodman, Rheem, Bryant, and York.",
    },

    "scenarios": {
        "repair": {
            "label": "Repair / Breakdown",
            "ai_bookable": True,
            "duration_minutes": 120,
            "pricing_rule": "$89 diagnostic fee; waive it immediately when a qualifying repair is approved.",
            "required_fields": [
                "symptom_description", "system_type", "is_completely_down",
                "zip_code", "street_address", "full_name", "callback_phone", "selected_slot",
            ],
            "intake_guidance": (
                "Ask what symptom the caller is experiencing, whether the system is "
                "completely down, and what type of system they have. Do not diagnose "
                "a mechanical fault remotely or quote repair work before inspection."
            ),
        },
        "maintenance_tune_up": {
            "label": "Seasonal Maintenance / Tune-Up",
            "ai_bookable": True,
            "duration_minutes": 120,
            "pricing_rule": "$99 for the first system and $69 for each additional system.",
            "required_fields": [
                "unit_count", "system_type", "system_operating_status",
                "zip_code", "street_address", "full_name", "callback_phone", "selected_slot",
            ],
            "intake_guidance": (
                "Ask how many separate heating or cooling systems need service and "
                "whether they are heating or cooling systems. Count systems, not "
                "thermostats. Confirm that each system is currently operating normally."
            ),
            "includes": [
                "full safety and performance inspection",
                "outdoor coil rinse",
                "condensate drain flush",
            ],
            "rules": [
                "If the system is not cooling or heating normally, is leaking, or is making loud noises, do not quote a tune-up; switch to the repair intake.",
                "Specialty filters, refrigerant, deep chemical coil cleaning, and repairs are extra and must be quoted separately.",
                "Do not perform or promise extra work without customer approval.",
                "The tune-up price remains payable even if additional issues are found.",
            ],
        },
        "new_system_estimate": {
            "label": "New System Replacement / Installation Estimate",
            "ai_bookable": False,
            "scheduling_owner_handled": True,
            "pricing_rule": "Estimate pricing has not been confirmed. Do not promise a free estimate or quote a fee.",
            "required_fields": [
                "current_system_age", "replacement_reason", "home_approx_sqft",
                "zip_code", "street_address", "full_name", "callback_phone",
            ],
            "intake_guidance": (
                "Collect system age, replacement reason, approximate home size, "
                "service address, ZIP code, name, and callback number. Send the "
                "request to the owner; do not book it directly."
            ),
        },
        "warranty_callback": {
            "label": "Previous Repair / Warranty Revisit",
            "ai_bookable": False,
            "scheduling_owner_handled": True,
            "pricing_rule": "Do not promise warranty coverage or a waived diagnostic fee. The owner reviews the previous service.",
            "required_fields": [
                "previous_visit_date", "previous_service_description", "ongoing_symptom",
                "full_name", "callback_phone", "street_address", "zip_code",
            ],
            "intake_guidance": (
                "Acknowledge the issue, collect the previous visit date and service "
                "details, and describe the ongoing symptom. The owner reviews the "
                "prior service and decides coverage, fees, and scheduling."
            ),
        },
        "emergency": {
            "label": "Safety Emergency",
            "ai_bookable": False,
            "triggers": [
                "smell of natural gas or rotten eggs",
                "carbon monoxide detector alarming",
                "smoke, sparks, or electrical burning smell",
                "major active water flooding near electrical equipment",
            ],
            "required_fields": [],
            "pricing_rule": "Do not quote a fee during a life-safety emergency.",
            "intake_guidance": (
                "Stop normal intake. Tell the caller to leave the building and call "
                "911 or the appropriate gas utility from outside or another safe "
                "location. Flag the call for human attention. Do not troubleshoot."
            ),
        },
    },

    "faqs": {
        "same_day_repairs": (
            "Our technicians carry common parts, so many repairs can be completed "
            "on the first visit, depending on the problem and parts availability."
        ),
        "financing": None,
        "licensing_insurance": None,
        "warranty": None,
        "membership_plan": None,
        "warranty_callback": (
            "Our team will review the previous service and determine the next steps. "
            "I can collect the details for the owner."
        ),
    },

    "objections": {
        "fee_too_high_or_free_estimate": {
            "trigger": "Caller says the diagnostic fee is too expensive or asks for a free repair estimate.",
            "response": (
                "I understand. The $89 visit is for diagnosing the existing system "
                "problem. If you approve a qualifying repair, we waive that diagnostic "
                "fee. A replacement estimate is a separate request that our owner reviews."
            ),
            "pivot_goal": "Ask for the next missing repair-intake detail.",
        },
        "fee_on_top_of_repair": {
            "trigger": "Caller asks whether the diagnostic fee is added on top of an approved repair.",
            "response": (
                "If you approve a qualifying repair, we waive the $89 diagnostic fee. "
                "If you decide not to proceed with the repair, the diagnostic fee remains payable."
            ),
            "pivot_goal": "Continue with the next missing intake detail.",
        },
        "after_hours_fee_pushback": {
            "trigger": "Caller asks about an after-hours or Sunday fee.",
            "response": "I don't have a confirmed after-hours fee to quote. I can pass the request to the team.",
            "pivot_goal": "Collect the details needed for owner review.",
        },
        "competitor_coupon_or_discount_request": {
            "trigger": "Caller requests a discount or asks for a fee waiver outside the stated policy.",
            "response": "I can't approve additional discounts or fee waivers over the phone.",
            "pivot_goal": "Continue with the next missing intake detail.",
        },
        "diagnostic_fee_on_old_unit_replacement": {
            "trigger": "Caller is considering replacing an older unit instead of repairing it.",
            "response": "I can collect details for a replacement estimate, which the owner will review. I can't confirm estimate pricing over the phone.",
            "pivot_goal": "Ask whether they want a repair visit or an owner-reviewed replacement estimate.",
        },
        "wants_ballpark_or_refrigerant_price": {
            "trigger": "Caller asks for an exact or ballpark repair or refrigerant price.",
            "response": "The cost depends on what the technician finds. The technician will inspect the system and provide a price for approval before doing repair work.",
            "pivot_goal": "Continue with the next missing repair-intake detail.",
        },
        "needs_spouse_approval": {
            "trigger": "Caller wants to consult a spouse or another decision-maker before booking.",
            "response": "Of course. I won't reserve or book an appointment unless you're ready to confirm it.",
            "pivot_goal": "Offer to continue when they are ready.",
        },
        "wait_time_too_long": {
            "trigger": "Caller says the earliest available appointment is too far away.",
            "response": "I understand. I can share the available appointment windows, but I can't promise an earlier cancellation slot.",
            "pivot_goal": "Offer the earliest currently available window.",
        },
        "shopping_around": {
            "trigger": "Caller says they are comparing service companies.",
            "response": "That's completely understandable. I can explain our diagnostic and tune-up pricing and check available appointment windows if you'd like.",
            "pivot_goal": "Answer the caller's question without pressuring them to book.",
        },
        "demands_manager_or_angry": {
            "trigger": "Caller is upset, disputes a previous service, or asks for a person.",
            "response": "I can flag this for the owner or team so a person can follow up. I can't complete a live transfer right now.",
            "action": "flag_human_handoff",
        },
    },

    "policies": {
        "emergency_escalation": {
            "triggers": [
                "smell of natural gas or rotten eggs",
                "carbon monoxide detector alarming",
                "smoke, sparks, or electrical burning smell from HVAC equipment",
                "active major water flooding near electrical equipment",
            ],
            "instruction": (
                "Immediately stop normal intake. Tell the caller to leave the building "
                "and call 911 or the appropriate gas utility from outside or another "
                "safe location. Flag the call for human attention."
            ),
        },
        "no_unauthorized_discounts": (
            "Do not invent discounts or waive fees. The $89 diagnostic fee is waived "
            "immediately when the customer approves a qualifying repair. Do not promise "
            "other fee waivers."
        ),
        "no_remote_diagnosis": (
            "Do not diagnose specific mechanical failures remotely or tell callers to "
            "open panels, touch wiring, or handle refrigerant. Ask only basic, safe "
            "questions about symptoms and system status."
        ),
        "arrival_windows": (
            "Appointments use two-hour arrival windows. The technician may contact "
            "the customer before arrival; do not promise a specific call-ahead interval."
        ),
        "adult_and_landlord_authorization": (
            "An adult aged 18 or older should be present during the visit. If the caller "
            "is a tenant, remind them to obtain landlord or property-manager approval "
            "before paid repair work begins."
        ),
        "payment_methods": None,
        "cancellation_policy": None,
        "sms_and_recording_consent": (
            "Ask for permission before sending SMS confirmations or updates. Follow "
            "the platform's recording-consent requirements; do not assume consent."
        ),
        "callback_confirmation": "Confirm the callback number before submitting a service booking.",
    },

    "booking": {
        "timezone": "Asia/Karachi",
        "slot_duration_minutes": 120,
        "normal_slots": [
            {"start": "08:00", "end": "10:00", "label": "8 AM–10 AM"},
            {"start": "10:00", "end": "12:00", "label": "10 AM–12 PM"},
            {"start": "12:00", "end": "14:00", "label": "12 PM–2 PM"},
            {"start": "14:00", "end": "16:00", "label": "2 PM–4 PM"},
        ],
        "working_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
        "working_hours": {"start": "08:00", "end": "17:00"},
        "overtime": {
            "enabled": False,
            "start": "18:00",
            "end": "20:00",
            "allowed_scenarios": ["repair"],
        },
        "ai_bookable_scenarios": ["repair", "maintenance_tune_up"],
        "owner_approval_required": False,
        "calendar_rules": [
            "Check Google Calendar before offering a slot.",
            "Recheck availability immediately before creating the booking.",
            "Prevent overlapping appointments.",
            "Events created manually by the owner also block availability.",
            "Create the Google Calendar event and save the appointment in Neon.",
            "Confirm the appointment to the caller only after both booking operations succeed.",
        ],
    },

    "human_handoff": {
        "enabled": True,
        "live_transfer_enabled": False,
        "action": "flag_human_handoff",
        "instruction": (
            "Flag the call for human follow-up. Never say that a person has joined "
            "the call or that a live transfer was completed."
        ),
    },
}
