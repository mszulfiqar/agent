"""Google Calendar event creation and deletion for HVAC appointments.

Availability checks live in availability.py. This module writes events only;
booking.py is responsible for coordinating the calendar event with the Neon
appointment record and for confirming a booking only after both succeed.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from availability import _get_access_token

CALENDAR_EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars"
TIMEZONE = "Asia/Karachi"
LOCAL_TZ = ZoneInfo(TIMEZONE)


class CalendarEventError(RuntimeError):
    """Raised when a Google Calendar event cannot be created or deleted."""


def _as_datetime(value: datetime | str) -> datetime:
    """Parse a datetime and assume Asia/Karachi when no timezone is supplied."""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Use an ISO 8601 date-time value.") from exc

    if not isinstance(value, datetime):
        raise TypeError("Event start and end must be datetime objects or ISO strings.")

    if value.tzinfo is None:
        return value.replace(tzinfo=LOCAL_TZ)
    return value.astimezone(LOCAL_TZ)


def _request(
    method: str,
    url: str,
    access_token: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Authorization": f"Bearer {access_token}"}
    if data is not None:
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            response_body = response.read()
            if not response_body:
                return {}
            return json.loads(response_body.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise CalendarEventError(
            f"Google Calendar event request failed (HTTP {exc.code}): {detail}"
        ) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise CalendarEventError("Could not communicate with Google Calendar.") from exc


def create_calendar_event(
    calendar_id: str,
    start: datetime | str,
    end: datetime | str,
    summary: str,
    description: str = "",
    location: str | None = None,
) -> dict[str, Any]:
    """Create an event and return Google's event data, including its event ID."""
    if not calendar_id or not calendar_id.strip():
        raise ValueError("A Google Calendar ID is required.")
    if not summary or not summary.strip():
        raise ValueError("An event summary is required.")

    start_dt = _as_datetime(start)
    end_dt = _as_datetime(end)
    if end_dt <= start_dt:
        raise ValueError("The event end must be later than its start.")

    event: dict[str, Any] = {
        "summary": summary.strip(),
        "description": description,
        "start": {"dateTime": start_dt.isoformat(), "timeZone": TIMEZONE},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": TIMEZONE},
    }
    if location:
        event["location"] = location.strip()

    encoded_calendar_id = urllib.parse.quote(calendar_id.strip(), safe="")
    url = f"{CALENDAR_EVENTS_URL}/{encoded_calendar_id}/events"
    result = _request("POST", url, _get_access_token(), event)

    if not result.get("id"):
        raise CalendarEventError("Google Calendar did not return an event ID.")
    return result


def delete_calendar_event(calendar_id: str, event_id: str) -> bool:
    """Delete an event by its Google Calendar ID and event ID."""
    if not calendar_id or not calendar_id.strip():
        raise ValueError("A Google Calendar ID is required.")
    if not event_id or not event_id.strip():
        raise ValueError("A Google Calendar event ID is required.")

    encoded_calendar_id = urllib.parse.quote(calendar_id.strip(), safe="")
    encoded_event_id = urllib.parse.quote(event_id.strip(), safe="")
    url = f"{CALENDAR_EVENTS_URL}/{encoded_calendar_id}/events/{encoded_event_id}"

    _request("DELETE", url, _get_access_token())
    return True


__all__ = [
    "CalendarEventError",
    "create_calendar_event",
    "delete_calendar_event",
]
