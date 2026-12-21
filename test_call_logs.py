"""Test call logging against Neon using the dedicated seed customer.

Run from the repository root:
    $env:PYTHONPATH = "."
    uv run python test_call_logs.py

Creates one completed test call log and leaves it in Neon for inspection.
"""

from __future__ import annotations

import asyncio
import json

from src.call_logs import (
    create_call_log,
    finish_call_log,
    flag_call_handoff,
    update_call_customer,
)
from src.database import close_db_pool, fetch_one

TEST_PHONE = "+1-555-010-0199"


async def main() -> None:
    try:
        customer = await fetch_one(
            """
            SELECT id, first_name, last_name
            FROM public.customers
            WHERE phone = $1
            LIMIT 1
            """,
            TEST_PHONE,
        )
        if customer is None:
            raise RuntimeError(
                "Seed customer not found. Run seed_booking_test.py first."
            )

        print("Creating test call log...")
        call = await create_call_log(
            caller_phone=TEST_PHONE,
            livekit_room_name="booking-test-call-logging",
            metadata={"test_record": True, "purpose": "call_logs integration test"},
        )
        call_id = call["id"]
        print(f"Call log created: {call_id}")

        await update_call_customer(call_id, customer["id"])
        print(f"Customer attached: {customer['first_name']} {customer['last_name']}")

        await flag_call_handoff(
            call_id,
            reason="Automated integration test: customer requested a human.",
        )
        print("Human handoff flag saved.")

        await finish_call_log(
            call_id,
            summary="Automated call logging integration test.",
            outcome="test_completed",
            call_status="completed",
            metadata={"test_verified": True},
        )
        print("Call finished and summary saved.")

        saved = await fetch_one(
            """
            SELECT
                id,
                customer_id,
                caller_phone,
                livekit_room_name,
                call_status,
                summary,
                outcome,
                human_handoff_requested,
                handoff_reason,
                started_at,
                ended_at,
                metadata
            FROM public.call_logs
            WHERE id = $1
            """,
            call_id,
        )
        if saved is None:
            raise RuntimeError("Call log was not found after saving.")

        metadata = saved["metadata"]
        if isinstance(metadata, str):
            metadata = json.loads(metadata)

        checks = {
            "customer linked": saved["customer_id"] == customer["id"],
            "call completed": saved["call_status"] == "completed",
            "summary saved": saved["summary"] == "Automated call logging integration test.",
            "handoff flagged": saved["human_handoff_requested"] is True,
            "handoff reason saved": bool(saved["handoff_reason"]),
            "end time saved": saved["ended_at"] is not None,
            "test metadata saved": metadata.get("test_verified") is True,
        }

        print("\nVerification:")
        for label, passed in checks.items():
            print(f"  {'PASS' if passed else 'FAIL'}: {label}")

        if not all(checks.values()):
            raise RuntimeError("One or more call log verification checks failed.")

        print("\nCALL LOG TEST PASSED")
        print(f"Neon call log ID: {call_id}")
        print("The test call log was left in Neon for inspection.")
        print("No real call was placed and no phone transfer was attempted.")

    finally:
        await close_db_pool()


if __name__ == "__main__":
    asyncio.run(main())
