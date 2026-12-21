# company_config.py

COMPANY_CONFIG = {
    # 1. Company Identity & Routing
    "company_name": "Apex Heating & Air",
    "agent_name": "Alex",
    "callback_display_number": "555-019-2834",
    "transfer_number": "+15550199999",  # On-call dispatcher / human escalation line

    # 2. Operating Hours & Dispatch Rules
    "hours": {
        "regular": "seven AM to seven PM, Monday through Saturday",
        "sunday": "Closed for routine maintenance; twenty-four-seven emergency dispatch available for urgent no-heat or no-cool calls",
        "after_hours_cutoff": "after seven PM Monday through Saturday, or anytime on Sunday",
    },

    # 3. Pricing & Promotions (Written in spoken-word format for natural TTS)
    "pricing": {
        "diagnostic_fee": "eighty-nine dollars",
        "diagnostic_policy": (
            "Our standard diagnostic visit is eighty-nine dollars, which covers a full system inspection "
            "by a licensed technician. That full fee goes straight toward your repair if you approve the work."
        ),
        "after_hours_fee": "one hundred twenty-nine dollars",
        "after_hours_policy": (
            "Our after-hours and Sunday emergency dispatch fee is one hundred twenty-nine dollars, "
            "which is also credited toward your repair."
        ),
        "tune_up_special": "seventy-nine dollars per system",
        "new_system_estimate": "Free in-home consultations and estimates for full system replacements",
    },

    # 4. Service Area & Equipment Scope
    "service_area": {
        "description": "greater Dallas and surrounding suburbs within twenty-five miles",
        "covered_zips": [
            "75001", "75002", "75006", "75007", "75019",
            "75023", "75024", "75025", "75034", "75035",
            "75201", "75204", "75205", "75206", "75214",
        ],
        "out_of_area_response": (
            "We currently only service homes within twenty-five miles of greater Dallas, so that ZIP code "
            "is just outside our coverage zone."
        ),
    },
    "equipment": {
        "services_residential": True,
        "services_commercial": False,
        "commercial_policy": (
            "We specialize exclusively in residential heating and cooling systems, so we don't service "
            "commercial buildings."
        ),
        "systems_supported": [
            "central air conditioners",
            "gas and electric furnaces",
            "heat pumps",
            "ductless mini-splits",
            "smart thermostats",
        ],
        "brands_serviced": "all major residential brands including Trane, Carrier, Lennox, Goodman, Rheem, Bryant, and York",
    },

    # 5. Scenario-Specific Intake Checklists
    "scenarios": {
        "repair": {
            "label": "Repair / Breakdown",
            "pricing_rule": (
                "Standard eighty-nine dollar diagnostic fee (waived with repair), "
                "or one hundred twenty-nine dollars after hours."
            ),
            "required_fields": [
                "symptom_description",   # e.g., blowing warm air, water leak, loud banging, thermostat blank
                "system_type",           # central AC, furnace, heat pump, or mini-split
                "is_completely_down",    # whether unit is totally off or still partially running
                "zip_code",
                "street_address",
                "full_name",
                "callback_phone",
                "selected_slot",
            ],
            "intake_guidance": (
                "Ask what symptom they are noticing, whether the system is completely down, "
                "and what type of system it is (such as central AC, furnace, or heat pump)."
            ),
        },
        "maintenance_tune_up": {
            "label": "Seasonal Maintenance / Tune-Up",
            "pricing_rule": "Seventy-nine dollars per system.",
            "required_fields": [
                "unit_count",            # number of AC/heating systems to service
                "system_type",           # AC, furnace, or heat pump
                "zip_code",
                "street_address",
                "full_name",
                "callback_phone",
                "selected_slot",
            ],
            "intake_guidance": (
                "Mention the seventy-nine dollar per system tune-up special, ask how many systems they want serviced "
                "and whether it is for cooling or heating, then book a standard daytime window."
            ),
        },
        "new_system_estimate": {
            "label": "New System Replacement / Installation Quote",
            "pricing_rule": "Free in-home estimate with a comfort advisor. Do NOT quote a diagnostic fee.",
            "required_fields": [
                "current_system_age",    # rough age of existing equipment
                "replacement_reason",    # broken beyond repair, high bills, or adding AC to a home
                "home_approx_sqft",      # helpful if known, skip if unsure
                "zip_code",
                "street_address",
                "full_name",
                "callback_phone",
                "selected_slot",
            ],
            "intake_guidance": (
                "Explain that new system quotes are completely free in-home estimates. Ask roughly how old "
                "their current system is and what is prompting the replacement."
            ),
        },
        "warranty_callback": {
            "label": "Recent Repair Callback / Warranty Revisit",
            "pricing_rule": "Zero diagnostic fee. Flag as priority warranty callback.",
            "required_fields": [
                "previous_visit_date",   # roughly when the technician was last there
                "ongoing_symptom",       # what is still happening
                "full_name",
                "callback_phone",
                "street_address",
                "zip_code",
                "selected_slot",
            ],
            "intake_guidance": (
                "Apologize for the ongoing trouble, reassure them there is no diagnostic charge, "
                "call `lookup_customer` to pull their past ticket, and ask roughly when the tech was last out."
            ),
        },
    },

    # 6. Company FAQs (Short spoken answers)
    "faqs": {
        "same_day_repairs": (
            "Yes, our trucks are stocked with the most common parts so we can complete most repairs on the very first visit."
        ),
        "warranty": (
            "All of our repairs are backed by a one-year parts and labor warranty."
        ),
        "financing": (
            "Yes, we offer flexible monthly financing options with approved credit on full system replacements—our comfort advisor can review those options on-site."
        ),
        "membership_plan": (
            "Our Comfort Club membership is nineteen dollars a month and includes two seasonal tune-ups a year, priority scheduling, and fifteen percent off repairs."
        ),
        "licensing_insurance": (
            "Yes, all of our technicians are fully licensed, background-checked, and insured."
        ),
        "warranty_callback": (
            "If we recently serviced your system and you're still having trouble, there is no new diagnostic fee—I will get a priority revisit scheduled for you right away."
        ),
    },

    # 7. Context-Aware Objection & Pushback Handling
    "objections": {
        "fee_too_high_or_free_estimate": {
            "trigger": "Caller says diagnostic fee is too expensive or mentions another company offers free estimates",
            "response": (
                "I completely understand. Free estimates are typically sales quotes for buying a brand-new unit, "
                "whereas our eighty-nine dollar visit sends a licensed technician to actually test and diagnose the problem—and "
                "that full fee goes toward your repair if you move forward."
            ),
            "pivot_goal": "Ask for the next missing intake detail (such as their ZIP code, address, or preferred time slot if not yet provided).",
        },
        "fee_on_top_of_repair": {
            "trigger": "Caller asks if the diagnostic fee is charged on top of the repair cost",
            "response": (
                "No, it does not stack on top. The eighty-nine dollars covers the full diagnostic inspection, "
                "and if you approve the repair, that entire eighty-nine dollars is credited toward your repair total."
            ),
            "pivot_goal": "Ask for the next missing intake detail to move the booking forward.",
        },
        "after_hours_fee_pushback": {
            "trigger": "Caller pushes back on the one hundred twenty-nine dollar after-hours or Sunday emergency fee",
            "response": (
                "That one hundred twenty-nine dollar rate covers dispatching an on-call technician outside regular hours, "
                "and it still goes toward your repair. If it can safely wait until our next regular window, "
                "I can book you at the standard eighty-nine dollar rate instead."
            ),
            "pivot_goal": "Ask whether they prefer the immediate after-hours dispatch or the next regular-rate window.",
        },
        "competitor_coupon_or_discount_request": {
            "trigger": "Caller asks for a discount, waives the fee, or mentions a cheaper competitor dispatch coupon",
            "response": (
                "I'm not able to discount our eighty-nine dollar diagnostic rate over the phone, though it includes a thorough "
                "inspection by a licensed technician and is credited toward your repair if you proceed."
            ),
            "pivot_goal": "Ask if they would still like to check our earliest open arrival window.",
        },
        "diagnostic_fee_on_old_unit_replacement": {
            "trigger": "Caller worries about paying a diagnostic fee if their old system ends up needing replacement",
            "response": (
                "If you're already leaning toward replacing an older unit, we offer free in-home replacement estimates with a comfort advisor. "
                "And if you book a diagnostic visit and end up replacing the system with us, we credit that fee toward the new unit."
            ),
            "pivot_goal": "Ask whether they would like a diagnostic repair visit or a free replacement estimate.",
        },
        "wants_ballpark_or_refrigerant_price": {
            "trigger": "Caller asks for an exact repair price, ballpark quote, or refrigerant/Freon cost per pound over the phone",
            "response": (
                "Without testing the system, a guess could be way off because the same symptom can be a simple sensor, "
                "a specific refrigerant type, or a larger part. Our tech tests it first and gives you an exact upfront price before doing any work."
            ),
            "pivot_goal": "Ask for the next missing intake detail so we can schedule a technician to inspect it.",
        },
        "needs_spouse_approval": {
            "trigger": "Caller says they need to check with their spouse or partner before booking",
            "response": (
                "No problem at all. I can tentatively hold a window for you right now so you don't lose the spot, "
                "and you can always adjust it later if needed."
            ),
            "pivot_goal": "Offer to reserve the earliest or previously discussed window, or ask morning vs. afternoon only if not yet discussed.",
        },
        "wait_time_too_long": {
            "trigger": "Caller says the earliest slot is too far out because their home is too hot or cold",
            "response": (
                "I totally get how uncomfortable that is. Let's lock in our earliest guaranteed window first, "
                "and I'll flag your ticket for our priority cancellation list so dispatch calls you the moment a tech opens up sooner."
            ),
            "pivot_goal": "Confirm the earliest slot and ask for the next missing detail (address, name, or callback number) to finalize the booking.",
        },
        "shopping_around": {
            "trigger": "Caller says they are just calling around to compare companies",
            "response": (
                "Totally fair. Just so you know, all our technicians are background-checked, carry common parts on the truck "
                "for same-day fixes, and never start a repair without your approval on the exact price."
            ),
            "pivot_goal": "Offer to check availability or move to the next missing intake detail if they want to see open times.",
        },
        "demands_manager_or_angry": {
            "trigger": "Caller is upset about a past service, billing dispute, or insists on speaking to a person",
            "response": (
                "I hear your frustration and I want to make sure this gets handled properly. "
                "Let me connect you directly with our dispatch supervisor right now."
            ),
            "action": "CALL transfer_to_human immediately",
        },
    },

    # 8. Strict Operational Policies & Guardrails
    "policies": {
        "emergency_escalation": {
            "triggers": [
                "smell of natural gas or rotten eggs",
                "carbon monoxide detector alarming",
                "smoke, sparks, or electrical burning smell from HVAC equipment",
                "active major water flooding near electrical panels or ceilings",
            ],
            "instruction": (
                "Immediately stop normal intake. Instruct the caller to leave the building right away "
                "and call 911 or their gas utility from outside. Then immediately call `transfer_to_human` "
                "if emergency HVAC shutoff assistance is needed."
            ),
        },
        "no_unauthorized_discounts": (
            "NEVER waive the diagnostic fee or invent discounts on your own. Only apply zero diagnostic fee "
            "for confirmed warranty callbacks or free new-system replacement estimates."
        ),
        "no_remote_diagnosis": (
            "NEVER diagnose specific mechanical part failures over the phone or tell callers to open panels, "
            "touch wiring, or check refrigerant lines. You may only ask basic surface checks like whether the "
            "thermostat screen is on and set to heat or cool."
        ),
        "arrival_windows": (
            "All appointments are booked in two-hour arrival windows. Our technician sends a text and calls "
            "about thirty minutes before arriving."
        ),
        "adult_and_landlord_authorization": (
            "An adult eighteen or older must be home during the visit. If the caller is a tenant or renter, "
            "politely remind them that landlord or property manager approval is needed before paid repairs begin."
        ),
        "payment_methods": (
            "We accept all major credit and debit cards as well as personal checks upon completion. "
            "Technicians do not carry cash on the trucks."
        ),
        "cancellation_policy": (
            "There is no fee to reschedule or cancel as long as you let us know at least two hours before your arrival window."
        ),
        "sms_and_recording_consent": (
            "Confirm whether it is okay to send a text message confirmation and technician arrival updates to their callback number."
        ),
    },
}