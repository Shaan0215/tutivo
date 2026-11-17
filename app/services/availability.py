"""Open times: turning a tutor's weekly hours into bookable slots.

open_slots() is the one place that decides which times can be booked. Booking
(Phase 4d) asks it again on the server before saving, so a time that just got
taken, is too soon, or falls on a day off can never be booked.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.extensions import db
from app.models.availability import AvailabilityBlock, AvailabilityRule
from app.utils.timeutil import (
    NonexistentLocalTime,
    format_time,
    local_to_utc,
    utc_to_local,
    utcnow,
)

SLOT_STEP_MINUTES = 30
MAX_RULES_PER_DAY = 6
MAX_DAYS_AHEAD = 120

# Quick starts: (label, weekdays, start minute, end minute).
PRESETS = {
    "after-school": ("Weekdays after school, 3:30 to 6:00 PM", tuple(range(5)), 930, 1080),
    "evenings": ("Weekday evenings, 6:00 to 9:00 PM", tuple(range(5)), 1080, 1260),
    "weekend-mornings": ("Weekend mornings, 9:00 AM to 12:00 PM", (5, 6), 540, 720),
}


@dataclass(frozen=True)
class Slot:
    starts_at: datetime  # UTC
    ends_at: datetime  # UTC


def rules_for(tutor_id: int) -> list[AvailabilityRule]:
    return list(
        db.session.scalars(
            db.select(AvailabilityRule)
            .filter_by(tutor_id=tutor_id)
            .order_by(AvailabilityRule.weekday, AvailabilityRule.start_minute)
        )
    )


def blocks_for(tutor_id: int, after: datetime | None = None) -> list[AvailabilityBlock]:
    query = db.select(AvailabilityBlock).filter_by(tutor_id=tutor_id)
    if after is not None:
        query = query.where(AvailabilityBlock.ends_at > after)
    return list(db.session.scalars(query.order_by(AvailabilityBlock.starts_at)))


def add_rule(tutor_id: int, weekday: int, start_minute: int, end_minute: int) -> str | None:
    """Add weekly hours. Returns None, or the reason it can't be added.

    Hours that touch or overlap existing hours on the same day are merged.
    """
    if not (0 <= weekday <= 6 and 0 <= start_minute < end_minute <= 1440):
        return "The end time must be after the start time."
    if end_minute - start_minute < 30:
        return "Open times need to be at least 30 minutes long."
    same_day = [r for r in rules_for(tutor_id) if r.weekday == weekday]
    for rule in same_day:
        if rule.start_minute <= end_minute and start_minute <= rule.end_minute:
            start_minute = min(start_minute, rule.start_minute)
            end_minute = max(end_minute, rule.end_minute)
            db.session.delete(rule)
            same_day = [r for r in same_day if r is not rule]
    if len(same_day) >= MAX_RULES_PER_DAY:
        return f"You can have up to {MAX_RULES_PER_DAY} sets of hours a day."
    db.session.add(
        AvailabilityRule(
            tutor_id=tutor_id, weekday=weekday, start_minute=start_minute, end_minute=end_minute
        )
    )
    return None


def block_days(tutor_id: int, first: date, last: date, tz_name: str) -> str | None:
    """Block whole days (from the start of `first` to the end of `last`, local time)."""
    if last < first:
        return "The last day must be on or after the first day."
    if (last - first).days > 365:
        return "Block up to a year at a time."
    starts = _start_of_day(first, tz_name)
    ends = _start_of_day(last + timedelta(days=1), tz_name)
    db.session.add(AvailabilityBlock(tutor_id=tutor_id, starts_at=starts, ends_at=ends))
    return None


def _start_of_day(day: date, tz_name: str) -> datetime:
    try:
        return local_to_utc(day, time(0, 0), tz_name)
    except NonexistentLocalTime:  # a few zones skip midnight on DST days
        return local_to_utc(day, time(1, 0), tz_name)


def _overlaps(start: datetime, end: datetime, ranges) -> bool:
    return any(start < r_end and r_start < end for r_start, r_end in ranges)


def open_slots(
    tutor,
    first_day: date,
    last_day: date,
    duration_minutes: int,
    *,
    busy: list[tuple[datetime, datetime]] | None = None,
    now: datetime | None = None,
) -> list[Slot]:
    """Every bookable start time from first_day to last_day (tutor's calendar days).

    A slot is open when it:
    - fits inside the tutor's weekly hours for that day, on the wall clock,
    - starts at least min_notice_hours from now,
    - doesn't touch a day off,
    - doesn't overlap a busy time, including the tutor's break before and after.
    Slots start every 30 minutes. Times that don't exist because the clocks
    jump forward are skipped.
    """
    profile = tutor.tutor_profile
    tz_name = tutor.timezone
    now = now or utcnow()
    earliest = now + timedelta(hours=profile.min_notice_hours if profile else 0)
    buffer = timedelta(minutes=profile.buffer_minutes if profile else 0)
    last_day = min(last_day, first_day + timedelta(days=MAX_DAYS_AHEAD))

    rules = rules_for(tutor.id)
    by_day: dict[int, list[AvailabilityRule]] = {}
    for rule in rules:
        by_day.setdefault(rule.weekday, []).append(rule)
    blocked = [(b.starts_at, b.ends_at) for b in blocks_for(tutor.id, after=now)]
    busy_padded = [(s - buffer, e + buffer) for s, e in (busy or [])]
    length = timedelta(minutes=duration_minutes)

    slots: list[Slot] = []
    day = first_day
    while day <= last_day:
        for rule in by_day.get(day.weekday(), []):
            minute = rule.start_minute
            while minute + duration_minutes <= rule.end_minute:
                clock = time(minute // 60, minute % 60)
                try:
                    start = local_to_utc(day, clock, tz_name)
                except NonexistentLocalTime:
                    minute += SLOT_STEP_MINUTES
                    continue
                end = start + length
                # The session must also end inside the hours on the wall clock
                # (it can't run past the end on a day the clocks change).
                local_end = utc_to_local(end, tz_name)
                end_minute = local_end.hour * 60 + local_end.minute
                fits = (local_end.date() == day and end_minute <= rule.end_minute) or (
                    rule.end_minute == 1440
                    and end_minute == 0
                    and local_end.date() == day + timedelta(days=1)
                )
                if (
                    fits
                    and start >= earliest
                    and not _overlaps(start, end, blocked)
                    and not _overlaps(start, end, busy_padded)
                ):
                    slots.append(Slot(start, end))
                minute += SLOT_STEP_MINUTES
        day += timedelta(days=1)
    slots.sort(key=lambda s: s.starts_at)
    return slots


def format_minutes(minute: int) -> str:
    """960 -> 4:00 PM"""
    if minute == 1440:
        return "12:00 AM"
    return format_time(time(minute // 60, minute % 60))


def open_windows(tutor, days: int = 7, now: datetime | None = None) -> list[Slot]:
    """The tutor's open hours over the next few days, as whole blocks
    ("Open, 4:00 to 6:00 PM"), minus days off and hours already gone.

    Shown as a quiet preview when the tutor has nothing booked. Bookings are
    not taken out: this is "when you're open", not "what's left"."""
    now = now or utcnow()
    tz_name = tutor.timezone
    today = utc_to_local(now, tz_name).date()
    blocked = [(b.starts_at, b.ends_at) for b in blocks_for(tutor.id, after=now)]
    windows: list[Slot] = []
    rules = rules_for(tutor.id)
    for offset in range(days):
        day = today + timedelta(days=offset)
        for rule in rules:
            if rule.weekday != day.weekday():
                continue
            try:
                start = local_to_utc(day, _clock(rule.start_minute), tz_name)
                end = (
                    _start_of_day(day + timedelta(days=1), tz_name)
                    if rule.end_minute == 1440
                    else local_to_utc(day, _clock(rule.end_minute), tz_name)
                )
            except NonexistentLocalTime:  # the hours start or end inside a clock change
                continue
            if end <= now or _overlaps(start, end, blocked):
                continue
            windows.append(Slot(start, end))
    windows.sort(key=lambda w: w.starts_at)
    return windows


def _clock(minute: int) -> time:
    return time(minute // 60, minute % 60)
