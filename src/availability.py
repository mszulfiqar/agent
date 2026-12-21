"""Google Calendar availability checks for fixed HVAC arrival windows.

OAuth credentials are read from the environment:
GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN.
The caller supplies the technician's Google Calendar ID (from the technicians
record in Neon). No calendar events are created in this module.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from company_config import COMPANY_CONFIG

TOKEN_URL = "https://oauth2.googleapis.com/token"
FREEBUSY_URL = "https://www.googleapis.com/calendar/v3/freeBusy"
TIMEZONE = "Asia/Karachi"
LOCAL_TZ = ZoneInfo(TIMEZONE)

# Fixed two-hour arrival windows. 4–6 PM is intentionally not bookable.
DEFAULT_SLOTS = (
    ("08:00", "10:00"),
    ("10:00", "12:00"),
    ("12:00", "14:00"),
    ("14:00", "16:00"),
)


class CalendarAvailabilityError(RuntimeError):
    """Raised when Google Calendar availability cannot be checked safely."""


def _load_oauth_settings() -> tuple[str, str, str]:
    load_dotenv(".env.local")
    load_dotenv()

    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    refresh_token = os.getenv("GOOGLE_REFRESH_TOKEN")

    missing = [
        name
        for name, value in (
            ("GOOGLE_CLIENT_ID", client_id),
            ("GOOGLE_CLIENT_SECRET", client_secret),
            ("GOOGLE_REFRESH_TOKEN", refresh_token),
        )
        if not value
    ]
    if missing:
        raise CalendarAvailabilityError(
            "Google Calendar OAuth settings are missing: " + ", ".join(missing)
        )

    return client_id, client_secret, refresh_token


def _post_form(url: str, values: dict[str, str]) -> dict[str, Any]:
    body = urllib.parse.urlencode(values).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise CalendarAvailabilityError(
            "Could not authenticate with Google Calendar."
        ) from exc


def _get_json(url: str, access_token: str, payload: dict[str, Any]) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise CalendarAvailabilityError(
            f"Google Calendar availability request failed (HTTP {exc.code}): {detail}"
        ) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise CalendarAvailabilityError(
            "Could not retrieve Google Calendar availability."
        ) from exc


def _get_access_token() -> str:
    client_id, client_secret, refresh_token = _load_oauth_settings()
    token_data = _post_form(
        TOKEN_URL,
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
    )
    access_token = token_data.get("access_token")
    if not access_token:
        raise CalendarAvailabilityError(
            "Google did not return an access token. Check the OAuth refresh token."
        )
    return str(access_token)


def _configured_slots() -> tuple[tuple[str, str], ...]:
    booking = COMPANY_CONFIG.get("booking", {})
    configured = booking.get("normal_slots")
    if not configured:
        return DEFAULT_SLOTS

    slots: list[tuple[str, str]] = []
    for item in configured:
        if isinstance(item, dict):
            start = item.get("start")
            end = item.get("end")
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            start, end = item
        else:
            raise CalendarAvailabilityError(
                "The normal_slots setting has an unsupported format."
            )
        if not start or not end:
            raise CalendarAvailabilityError("A configured calendar slot is incomplete.")
        slots.append((str(start), str(end)))
    return tuple(slots)


def _parse_slot_day(
    requested_date: date | str, start: str, end: str
) -> tuple[datetime, datetime]:
    try:
        day = (
            requested_date
            if isinstance(requested_date, date)
            else date.fromisoformat(requested_date)
        )
        start_time = time.fromisoformat(start)
        end_time = time.fromisoformat(end)
    except (TypeError, ValueError) as exc:
        raise ValueError("Use a valid date (YYYY-MM-DD) and 24-hour slot times.") from exc

    start_dt = datetime.combine(day, start_time, tzinfo=LOCAL_TZ)
    end_dt = datetime.combine(day, end_time, tzinfo=LOCAL_TZ)
    if end_dt <= start_dt:
        raise ValueError("The slot end time must be later than its start time.")
    return start_dt, end_dt


def _is_working_day(day: date) -> bool:
    # Monday=0 through Saturday=5; Sunday=6.
    return day.weekday() < 6


def _fetch_busy_periods(
    calendar_id: str,
    time_min: datetime,
    time_max: datetime,
) -> list[tuple[datetime, datetime]]:
    access_token = _get_access_token()
    result = _get_json(
        FREEBUSY_URL,
        access_token,
        {
            "timeMin": time_min.isoformat(),
            "timeMax": time_max.isoformat(),
            "timeZone": TIMEZONE,
            "items": [{"id": calendar_id}],
        },
    )
    calendar = result.get("calendars", {}).get(calendar_id)
    if calendar is None:
        raise CalendarAvailabilityError(
            "Google Calendar did not return availability for the requested calendar."
        )
    if calendar.get("errors"):
        raise CalendarAvailabilityError(
            f"Google Calendar reported an error: {calendar['errors']}"
        )

    busy: list[tuple[datetime, datetime]] = []
    for period in calendar.get("busy", []):
        try:
            busy_start = datetime.fromisoformat(period["start"].replace("Z", "+00:00"))
            busy_end = datetime.fromisoformat(period["end"].replace("Z", "+00:00"))
        except (KeyError, ValueError) as exc:
            raise CalendarAvailabilityError(
                "Google Calendar returned an invalid busy interval."
            ) from exc
        busy.append((busy_start, busy_end))
    return busy


def _overlaps(
    start: datetime,
    end: datetime,
    busy_periods: list[tuple[datetime, datetime]],
) -> bool:
    return any(
        start < busy_end and end > busy_start
        for busy_start, busy_end in busy_periods
    )


def get_available_slots(
    calendar_id: str,
    requested_date: date | str,
) -> list[dict[str, str]]:
    """Return available fixed two-hour windows for one technician calendar."""
    if not calendar_id or not calendar_id.strip():
        raise ValueError("A technician Google Calendar ID is required.")

    try:
        day = (
            requested_date
            if isinstance(requested_date, date)
            else date.fromisoformat(requested_date)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("Use a valid date in YYYY-MM-DD format.") from exc

    if not _is_working_day(day):
        return []

    intervals = [
        _parse_slot_day(day, start, end)
        for start, end in _configured_slots()
    ]
    now = datetime.now(LOCAL_TZ)
    future_intervals = [(start, end) for start, end in intervals if end > now]
    if not future_intervals:
        return []

    range_start = min(start for start, _ in future_intervals)
    range_end = max(end for _, end in future_intervals)
    busy_periods = _fetch_busy_periods(calendar_id.strip(), range_start, range_end)

    available: list[dict[str, str]] = []
    for start, end in future_intervals:
        if not _overlaps(start, end, busy_periods):
            available.append(
                {
                    "date": day.isoformat(),
                    "start": start.isoformat(),
                    "end": end.isoformat(),
                    "label": f"{start.strftime('%I:%M %p').lstrip('0')}–"
                    f"{end.strftime('%I:%M %p').lstrip('0')}",
                }
            )
    return available


def check_slot_availability(
    calendar_id: str,
    requested_date: date | str,
    slot_start: str,
    slot_end: str,
) -> dict[str, Any]:
    """Check one exact arrival window against all busy Google Calendar events."""
    if not calendar_id or not calendar_id.strip():
        raise ValueError("A technician Google Calendar ID is required.")

    start, end = _parse_slot_day(requested_date, slot_start, slot_end)
    if not _is_working_day(start.date()):
        return {
            "available": False,
            "reason": "The business is closed on Sundays.",
            "date": start.date().isoformat(),
        }

    if end <= datetime.now(LOCAL_TZ):
        return {
            "available": False,
            "reason": "That appointment window has already passed.",
            "date": start.date().isoformat(),
        }

    if (slot_start, slot_end) not in _configured_slots():
        return {
            "available": False,
            "reason": "That is not one of the configured appointment windows.",
            "date": start.date().isoformat(),
        }

    busy_periods = _fetch_busy_periods(calendar_id.strip(), start, end)
    available = not _overlaps(start, end, busy_periods)
    return {
        "available": available,
        "date": start.date().isoformat(),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "reason": (
            None
            if available
            else "The technician's calendar is busy during this window."
        ),
    }


__all__ = [
    "CalendarAvailabilityError",
    "check_slot_availability",
    "get_available_slots",
]
