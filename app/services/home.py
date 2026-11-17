"""What each person's home screen shows. Phase 4e."""

from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import or_

from app.extensions import db
from app.models import RescheduleProposal, TutoringSession, User
from app.services import booking, connections, payments
from app.utils.timeutil import group_by_local_day, long_date, utc_to_local, utcnow

# How many sessions after the next one the Home "Coming up" agenda shows.
COMING_UP = 5


@dataclass
class Home:
    session_requests: list = field(default_factory=list)
    to_complete: list = field(default_factory=list)
    proposals: list = field(default_factory=list)
    connection_requests: list = field(default_factory=list)
    next_session: TutoringSession | None = None
    upcoming_count: int = 0
    recent_summaries: list = field(default_factory=list)
    held_requests: list = field(default_factory=list)
    payments_reported: list = field(default_factory=list)
    payments_due: list = field(default_factory=list)
    earnings: dict | None = None
    hours: dict | None = None
    # Upcoming sessions after the next one, for the "Coming up" agenda.
    upcoming: list = field(default_factory=list)
    upcoming_days: list = field(default_factory=list)
    # The headline: "Tuesday, Nov 17" above "2 sessions today".
    date_line: str = ""
    headline: str = ""

    @property
    def needs_count(self) -> int:
        return (
            len(self.session_requests)
            + len(self.to_complete)
            + len(self.proposals)
            + len(self.connection_requests)
            + len(self.payments_reported)
        )

    @property
    def needs_action(self) -> bool:
        return bool(
            self.session_requests
            or self.to_complete
            or self.proposals
            or self.connection_requests
            or self.payments_reported
        )


def _mine(user: User):
    column = TutoringSession.tutor_id if user.role == "tutor" else TutoringSession.client_id
    return db.select(TutoringSession).where(column == user.id)


def build(user: User) -> Home:
    now = utcnow()
    home = Home()
    upcoming = [
        s
        for s in db.session.scalars(
            _mine(user)
            .where(TutoringSession.status.in_(booking.ACTIVE), TutoringSession.ends_at > now)
            .order_by(TutoringSession.starts_at)
        )
        if user.role != "tutor" or booking.visible_to_tutor(s)
    ]
    confirmed = [s for s in upcoming if s.status == "confirmed"]
    home.next_session = confirmed[0] if confirmed else None
    home.upcoming_count = len(upcoming)
    home.upcoming = [s for s in upcoming if s is not home.next_session][:COMING_UP]
    home.upcoming_days = group_by_local_day(home.upcoming, user.timezone, now)
    home.date_line, home.headline = headline(user, now)

    home.proposals = list(
        db.session.scalars(
            db.select(RescheduleProposal)
            .join(TutoringSession, TutoringSession.id == RescheduleProposal.session_id)
            .where(
                RescheduleProposal.status == "open",
                RescheduleProposal.proposed_by != user.id,
                or_(TutoringSession.tutor_id == user.id, TutoringSession.client_id == user.id),
            )
            .order_by(RescheduleProposal.new_starts_at)
        )
    )

    if user.role == "tutor":
        home.session_requests = [s for s in upcoming if s.status == "requested"]
        home.to_complete = list(
            db.session.scalars(
                _mine(user)
                .where(TutoringSession.status == "confirmed", TutoringSession.starts_at <= now)
                .order_by(TutoringSession.starts_at)
            )
        )
        home.connection_requests = connections.connections_for(user, "pending")
        free = user.tutor_profile is None or user.tutor_profile.payment_mode == "free"
        if free:
            home.hours = payments.hours(user)
        else:
            home.earnings = payments.earnings(user)
            home.payments_reported = [
                p for p in payments.outstanding_for_tutor(user) if p.status == "client_reported"
            ]
    else:
        home.payments_due = payments.outstanding_for_payer(user)
        home.held_requests = [
            s for s in upcoming if s.status == "requested" and not user.is_verified
        ]
        home.recent_summaries = list(
            db.session.scalars(
                _mine(user)
                .where(TutoringSession.status == "completed", TutoringSession.summary.isnot(None))
                .order_by(TutoringSession.starts_at.desc())
                .limit(3)
            )
        )
    return home


def headline(user: User, now) -> tuple[str, str]:
    """("Tuesday, Nov 17", "2 sessions today"), in the person's own time zone.

    Counts confirmed sessions that start on today's local date, including ones
    that already happened today."""
    today = utc_to_local(now, user.timezone).date()
    starts = db.session.scalars(
        _mine(user)
        .with_only_columns(TutoringSession.starts_at)
        .where(
            TutoringSession.status.in_(("confirmed", "completed")),
            TutoringSession.starts_at > now - timedelta(days=2),
            TutoringSession.starts_at < now + timedelta(days=2),
        )
    )
    count = sum(1 for start in starts if utc_to_local(start, user.timezone).date() == today)
    if count == 0:
        text = "Nothing today"
    elif count == 1:
        text = "1 session today"
    else:
        text = f"{count} sessions today"
    return long_date(today), text


def requests_waiting_count(tutor: User) -> int:
    """Session requests waiting for this tutor, in one COUNT query (for the navigation).

    Matches the "Needs you" list: upcoming, and only from clients who confirmed
    their email (booking.visible_to_tutor)."""
    from sqlalchemy import func

    return (
        db.session.scalar(
            db.select(func.count(TutoringSession.id))
            .join(User, User.id == TutoringSession.client_id)
            .where(
                TutoringSession.tutor_id == tutor.id,
                TutoringSession.status == "requested",
                TutoringSession.ends_at > utcnow(),
                User.email_verified_at.isnot(None),
            )
        )
        or 0
    )
