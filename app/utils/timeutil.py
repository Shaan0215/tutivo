"""Time zone helpers.

Rule: every moment is stored in UTC. It is converted to a person's own time
zone only when shown to them, or when turning "4:00 PM on Tuesday in the
tutor's zone" into a stored moment.
"""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones


class NonexistentLocalTime(ValueError):
    """A clock time that is skipped when daylight saving time starts (for example 2:30 AM)."""


def utcnow() -> datetime:
    return datetime.now(UTC)


def is_valid_timezone(name: str) -> bool:
    if not name or name not in available_timezones():
        return False
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def local_to_utc(day: date, clock: time, tz_name: str) -> datetime:
    """Turn a date and clock time in a time zone into a UTC moment.

    When clocks fall back, a time like 1:30 AM happens twice; the first one is
    used. When clocks spring forward, a time like 2:30 AM never happens, and
    NonexistentLocalTime is raised so callers can skip it.
    """
    zone = ZoneInfo(tz_name)
    local = datetime.combine(day, clock).replace(tzinfo=zone, fold=0)
    as_utc = local.astimezone(UTC)
    if as_utc.astimezone(zone).replace(tzinfo=None) != local.replace(tzinfo=None):
        raise NonexistentLocalTime(f"{clock:%H:%M} on {day} doesn't exist in {tz_name}.")
    return as_utc


def utc_to_local(moment: datetime, tz_name: str) -> datetime:
    if moment.tzinfo is None:
        raise ValueError("The datetime must include a time zone.")
    return moment.astimezone(ZoneInfo(tz_name))


_TIME_PATTERN = re.compile(r"^(\d{1,2})(?::?(\d{2}))?\s*([ap])?\.?\s*m?\.?$")


def parse_time_input(text: str) -> time:
    """Read a clock time the way people type it.

    Accepts "4pm", "4 PM", "4:00 PM", "4:30p.m.", "16:00", "1600", "noon", and
    "midnight". A bare hour like "4" is rejected because it could mean AM or PM.
    """
    cleaned = text.strip().lower().replace(" ", "")
    if cleaned == "noon":
        return time(12, 0)
    if cleaned == "midnight":
        return time(0, 0)
    match = _TIME_PATTERN.match(cleaned)
    if not match:
        raise ValueError(f"Enter a time like 4:00 PM or 16:00, not {text.strip()!r}.")
    hour, minute, meridiem = int(match.group(1)), int(match.group(2) or 0), match.group(3)
    if minute > 59:
        raise ValueError("Minutes must be between 00 and 59.")
    if meridiem:
        if not 1 <= hour <= 12:
            raise ValueError("With AM or PM, the hour must be between 1 and 12.")
        hour = hour % 12 + (12 if meridiem == "p" else 0)
    else:
        if match.group(2) is None:
            raise ValueError("Add AM or PM, for example 4 PM.")
        if hour > 23:
            raise ValueError("The hour must be between 0 and 23.")
    return time(hour, minute)


def format_time(clock: time | datetime) -> str:
    """4:00 PM"""
    hour12 = clock.hour % 12 or 12
    return f"{hour12}:{clock.minute:02d} {'AM' if clock.hour < 12 else 'PM'}"


def format_date(day: date | datetime) -> str:
    """Tue, Nov 18"""
    return f"{day:%a}, {day:%b} {day.day}"


def format_session_time(
    start: datetime, end: datetime, viewer_tz: str, other_tz: str | None = None
) -> str:
    """Tue, Nov 18 · 4:00 to 5:00 PM, in the viewer's time zone (DESIGN.md §9).

    The zone abbreviation is added when the other person is in a different zone.
    """
    local_start = utc_to_local(start, viewer_tz)
    local_end = utc_to_local(end, viewer_tz)
    start_text, end_text = format_time(local_start), format_time(local_end)
    same_half = (local_start.hour < 12) == (local_end.hour < 12)
    same_day = local_start.date() == local_end.date()
    if same_half and same_day:
        start_text = start_text.rsplit(" ", 1)[0]
    text = f"{format_date(local_start)} · {start_text} to {end_text}"
    if other_tz and _offset_differs(start, viewer_tz, other_tz):
        text += f" {local_start.tzname()}"
    return text


def _offset_differs(moment: datetime, tz_a: str, tz_b: str) -> bool:
    offset_a = utc_to_local(moment, tz_a).utcoffset() or timedelta(0)
    offset_b = utc_to_local(moment, tz_b).utcoffset() or timedelta(0)
    return offset_a != offset_b


@dataclass(frozen=True)
class AgendaDay:
    """One day of an agenda: the date in the viewer's zone and what's on it."""

    day: date
    relative: str | None  # "Today" or "Tomorrow", otherwise None
    label: str  # "Tue, Nov 17"
    items: list


def group_by_local_day(items, tz_name: str, now: datetime, start=lambda item: item.starts_at):
    """Group items by the viewer's local calendar day, keeping their order.

    Used by the Home and Sessions agendas. A session at 11:30 PM in New York is
    on that New York day, even though it's the next day in UTC."""
    today = utc_to_local(now, tz_name).date()
    days: dict[date, list] = {}
    for item in items:
        days.setdefault(utc_to_local(start(item), tz_name).date(), []).append(item)
    relative = {today: "Today", today + timedelta(days=1): "Tomorrow"}
    return [
        AgendaDay(day=day, relative=relative.get(day), label=format_date(day), items=entries)
        for day, entries in days.items()
    ]


def long_date(day: date | datetime) -> str:
    """Tuesday, Nov 17"""
    return f"{day:%A}, {day:%b} {day.day}"
