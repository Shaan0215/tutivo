"""Week and month calendar views. Phase 4e.

Times are shown in the viewer's time zone. The week grid has one row per
15 minutes between the first and last hour that has anything in it
(at least 8 AM to 6 PM), so the grid isn't mostly empty.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.extensions import db
from app.models import TutoringSession, User
from app.services import booking
from app.utils.timeutil import NonexistentLocalTime, local_to_utc, utc_to_local, utcnow

SHOWN_STATUSES = ("requested", "confirmed", "completed", "no_show")
ROW_MINUTES = 15


@dataclass
class Placed:
    session: TutoringSession
    local_start: datetime
    local_end: datetime
    column: int = 0
    row: int = 0
    span: int = 0


def _day_start_utc(day: date, tz: str) -> datetime:
    try:
        return local_to_utc(day, time(0, 0), tz)
    except NonexistentLocalTime:
        return local_to_utc(day, time(1, 0), tz)


def sessions_between(user: User, first: date, last: date) -> list[Placed]:
    tz = user.timezone
    start, end = _day_start_utc(first, tz), _day_start_utc(last + timedelta(days=1), tz)
    column = TutoringSession.tutor_id if user.role == "tutor" else TutoringSession.client_id
    rows = db.session.scalars(
        db.select(TutoringSession)
        .where(
            column == user.id,
            TutoringSession.status.in_(SHOWN_STATUSES),
            TutoringSession.starts_at < end,
            TutoringSession.ends_at > start,
        )
        .order_by(TutoringSession.starts_at)
    )
    placed = []
    for session in rows:
        if user.role == "tutor" and not booking.visible_to_tutor(session):
            continue
        placed.append(
            Placed(session, utc_to_local(session.starts_at, tz), utc_to_local(session.ends_at, tz))
        )
    return placed


def week(user: User, anchor: date) -> dict:
    monday = anchor - timedelta(days=anchor.weekday())
    days = [monday + timedelta(days=i) for i in range(7)]
    placed = [p for p in sessions_between(user, days[0], days[-1]) if p.local_start.date() in days]

    first_hour, last_hour = 8, 18
    for p in placed:
        first_hour = min(first_hour, p.local_start.hour)
        end_hour = p.local_end.hour + (1 if p.local_end.minute else 0)
        if p.local_end.date() != p.local_start.date():
            end_hour = 24
        last_hour = max(last_hour, end_hour)

    window = first_hour * 60
    for p in placed:
        start_minute = p.local_start.hour * 60 + p.local_start.minute
        if p.local_end.date() != p.local_start.date():
            end_minute = 24 * 60
        else:
            end_minute = p.local_end.hour * 60 + p.local_end.minute
        p.column = days.index(p.local_start.date()) + 2  # column 1 is the hour labels
        p.row = (start_minute - window) // ROW_MINUTES + 2  # row 1 is the day headers
        p.span = max(2, (end_minute - start_minute) // ROW_MINUTES)

    now_local = utc_to_local(utcnow(), user.timezone)
    now_row = None
    if now_local.date() in days and first_hour <= now_local.hour < last_hour:
        minute = now_local.hour * 60 + now_local.minute
        now_row = (minute - window) // ROW_MINUTES + 2
    return {
        "days": days,
        "placed": placed,
        "hours": list(range(first_hour, last_hour)),
        "hour_row": lambda hour: (hour * 60 - window) // ROW_MINUTES + 2,
        "rows": (last_hour - first_hour) * 60 // ROW_MINUTES + 1,
        "today": now_local.date(),
        "now_row": now_row,
        "now_column": days.index(now_local.date()) + 2 if now_local.date() in days else None,
        "previous": monday - timedelta(days=7),
        "next": monday + timedelta(days=7),
    }


def month(user: User, anchor: date) -> dict:
    first = anchor.replace(day=1)
    next_month = (first + timedelta(days=32)).replace(day=1)
    grid_start = first - timedelta(days=first.weekday())
    grid_end = next_month - timedelta(days=1)
    grid_end += timedelta(days=6 - grid_end.weekday())
    by_day: dict[date, list[Placed]] = {}
    for p in sessions_between(user, grid_start, grid_end):
        by_day.setdefault(p.local_start.date(), []).append(p)
    weeks, day = [], grid_start
    while day <= grid_end:
        weeks.append([day + timedelta(days=i) for i in range(7)])
        day += timedelta(days=7)
    return {
        "first": first,
        "weeks": weeks,
        "by_day": by_day,
        "today": utc_to_local(utcnow(), user.timezone).date(),
        "previous": (first - timedelta(days=1)).replace(day=1),
        "next": next_month,
    }
