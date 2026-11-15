"""Numbers for the admin metrics page and the weekly snapshot (PLAN.md Phase 6).

Everything is counted from the core tables and the `events` table. No personal
content is used, and no outside analytics service is involved.
"""

import csv
import io
from datetime import date, datetime, timedelta

from sqlalchemy import func

from app.extensions import db
from app.models import Connection, Event, MetricSnapshot, TutoringSession, TutorProfile, User
from app.services.data_rights import DELETED_DOMAIN
from app.utils.timeutil import utcnow

FUNNELS = [
    # (label, starting event, finishing event)
    ("Signup: email confirmed", "signup.completed", "email.verified"),
    ("Tutor: setup finished, then open times set", "tutor.setup_completed", "availability.saved"),
    ("Client: connected, then first booking", "connection.accepted", "session.requested"),
]


def _count(query) -> int:
    return db.session.scalar(query) or 0


def _real_users():
    return db.select(func.count(User.id)).where(
        User.deactivated_at.is_(None), User.email.notlike(f"%@{DELETED_DOMAIN}")
    )


def _people_with(event_name: str, since: datetime | None = None) -> set[int]:
    query = db.select(Event.user_id).where(Event.name == event_name, Event.user_id.isnot(None))
    if since is not None:
        query = query.where(Event.created_at >= since)
    return set(db.session.scalars(query))


def compute(now: datetime | None = None) -> dict:
    now = now or utcnow()
    week_ago = now - timedelta(days=7)
    counts = {
        role: _count(_real_users().where(User.role == role))
        for role in ("tutor", "student", "parent")
    }
    completed = db.session.execute(
        db.select(TutoringSession.starts_at, TutoringSession.ends_at).where(
            TutoringSession.status == "completed"
        )
    ).all()
    hours = round(sum((e - s).total_seconds() for s, e in completed) / 3600, 1)

    weekly_active = len(
        set(db.session.scalars(db.select(Event.user_id).where(Event.created_at >= week_ago)))
        - {None}
    )
    # 4-week retention: of people who signed up 4 to 5 weeks ago, the share
    # who did anything in the last 7 days.
    cohort = set(
        db.session.scalars(
            db.select(User.id).where(
                User.created_at >= now - timedelta(days=35),
                User.created_at < now - timedelta(days=28),
                User.role.in_(("tutor", "student", "parent")),
            )
        )
    )
    active_recently = set(
        db.session.scalars(
            db.select(Event.user_id).where(Event.created_at >= week_ago, Event.user_id.in_(cohort))
        )
    )
    retention = round(100 * len(active_recently) / len(cohort)) if cohort else None

    funnels = []
    for label, start, finish in FUNNELS:
        started = _people_with(start)
        finished = _people_with(finish) & started
        funnels.append(
            {
                "label": label,
                "started": len(started),
                "finished": len(finished),
                "percent": round(100 * len(finished) / len(started)) if started else None,
            }
        )
    funnels.append({"label": "Autopay setup", "started": None, "finished": None, "percent": None})

    return {
        "tutors": counts["tutor"],
        "students": counts["student"],
        "parents": counts["parent"],
        "tutors_set_up": _count(
            db.select(func.count(TutorProfile.user_id)).where(
                TutorProfile.setup_completed_at.isnot(None)
            )
        ),
        "active_connections": _count(
            db.select(func.count(Connection.id)).where(Connection.status == "accepted")
        ),
        "sessions_booked": _count(db.select(func.count(TutoringSession.id))),
        "sessions_completed": len(completed),
        "hours_completed": hours,
        "sessions_this_week": _count(
            db.select(func.count(TutoringSession.id)).where(
                TutoringSession.status == "completed",
                TutoringSession.starts_at >= week_ago,
            )
        ),
        "weekly_active_users": weekly_active,
        "four_week_retention_percent": retention,
        "funnels": funnels,
    }


def week_start(day: date) -> str:
    return (day - timedelta(days=day.weekday())).isoformat()


def save_weekly_snapshot(now: datetime | None = None) -> MetricSnapshot:
    """The scheduled job. Safe to run every 15 minutes: one row per week,
    refreshed until the week ends."""
    now = now or utcnow()
    key = week_start(now.date())
    snapshot = db.session.scalar(db.select(MetricSnapshot).filter_by(week_start=key))
    data = compute(now)
    if snapshot is None:
        snapshot = MetricSnapshot(week_start=key, data=data)
        db.session.add(snapshot)
    else:
        snapshot.data = data
    db.session.commit()
    return snapshot


SNAPSHOT_COLUMNS = [
    "tutors",
    "students",
    "parents",
    "active_connections",
    "sessions_booked",
    "sessions_completed",
    "hours_completed",
    "sessions_this_week",
    "weekly_active_users",
    "four_week_retention_percent",
]


def snapshots_csv() -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["week_start", *SNAPSHOT_COLUMNS])
    for snapshot in db.session.scalars(
        db.select(MetricSnapshot).order_by(MetricSnapshot.week_start)
    ):
        writer.writerow([snapshot.week_start, *[snapshot.data.get(c) for c in SNAPSHOT_COLUMNS]])
    return out.getvalue()
