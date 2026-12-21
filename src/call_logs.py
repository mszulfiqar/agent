"""Neon call logging helpers for the HVAC voice agent."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID
import json

from .database import execute_returning


async def create_call_log(
    *,
    caller_phone: str | None = None,
    livekit_room_name: str | None = None,
    customer_id: UUID | str | None = None,
    call_direction: str = "inbound",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a call log when a LiveKit call begins."""
    if call_direction not in {"inbound", "outbound"}:
        raise ValueError("call_direction must be 'inbound' or 'outbound'.")

    row = await execute_returning(
        """
        INSERT INTO public.call_logs (
            customer_id,
            caller_phone,
            livekit_room_name,
            call_direction,
            call_status,
            started_at,
            metadata
        )
        VALUES ($1, $2, $3, $4, 'in_progress', NOW(), $5::jsonb)
        RETURNING *
        """,
        UUID(str(customer_id)) if customer_id else None,
        caller_phone.strip() if caller_phone else None,
        livekit_room_name.strip() if livekit_room_name else None,
        call_direction,
        json.dumps(metadata or {}),
    )
    if row is None:
        raise RuntimeError("Could not create the call log.")
    return dict(row)


async def update_call_customer(
    call_id: UUID | str,
    customer_id: UUID | str,
) -> dict[str, Any]:
    """Attach a customer to an existing call log after caller lookup."""
    row = await execute_returning(
        """
        UPDATE public.call_logs
        SET customer_id = $2
        WHERE id = $1
        RETURNING *
        """,
        UUID(str(call_id)),
        UUID(str(customer_id)),
    )
    if row is None:
        raise ValueError("Call log was not found.")
    return dict(row)


async def flag_call_handoff(
    call_id: UUID | str,
    *,
    reason: str,
) -> dict[str, Any]:
    """Record that a human handoff was requested; does not transfer the call."""
    if not reason or not reason.strip():
        raise ValueError("A handoff reason is required.")

    row = await execute_returning(
        """
        UPDATE public.call_logs
        SET human_handoff_requested = TRUE,
            handoff_reason = $2
        WHERE id = $1
        RETURNING *
        """,
        UUID(str(call_id)),
        reason.strip(),
    )
    if row is None:
        raise ValueError("Call log was not found.")
    return dict(row)


async def finish_call_log(
    call_id: UUID | str,
    *,
    summary: str | None = None,
    outcome: str | None = None,
    call_status: str = "completed",
    ended_at: datetime | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Finish a call log and save its summary/outcome."""
    if call_status not in {"completed", "failed", "abandoned"}:
        raise ValueError("call_status must be completed, failed, or abandoned.")

    row = await execute_returning(
        """
        UPDATE public.call_logs
        SET call_status = $2,
            summary = $3,
            outcome = $4,
            ended_at = COALESCE($5, NOW()),
            metadata = CASE
                WHEN $6::jsonb = '{}'::jsonb THEN metadata
                ELSE metadata || $6::jsonb
            END
        WHERE id = $1
        RETURNING *
        """,
        UUID(str(call_id)),
        call_status,
        summary,
        outcome,
        ended_at,
        json.dumps(metadata or {}),
    )
    if row is None:
        raise ValueError("Call log was not found.")
    return dict(row)


__all__ = [
    "create_call_log",
    "finish_call_log",
    "flag_call_handoff",
    "update_call_customer",
]
