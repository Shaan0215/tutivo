"""Booking and the session lifecycle. Phase 4d.

Every rule is checked here, on the server, no matter what the screen showed:
- the two people are connected (original check 1),
- the time is in the future and inside the tutor's open times, with enough
  notice (original check 2, now via open_slots()),
- it doesn't overlap another session, including the tutor's break (original
  check 3, now with the buffer),
- the price is the one the client saw (PLAN.md §2.1).
"""

from datetime import date, datetime, timedelta

from flask import current_app

from app.extensions import db
from app.models import Learner, RescheduleProposal, TutoringSession, User
from app.models.sessions import DURATIONS
from app.services import availability, connections
from app.services.events import track
from app.services.session_emails import notify
from app.utils.money import price_for_minutes
from app.utils.timeutil import utc_to_local, utcnow

ACTIVE = ("requested", "confirmed")
BOOKING_DAYS = 14
# A client can have this many requests waiting with one tutor at a time.
MAX_OPEN_REQUESTS = 3
# A request still unanswered this close to its start time expires.
REQUEST_EXPIRY = timedelta(hours=2)
EXPIRED_REASON = "The tutor didn't answer in time, so the request expired."
TAKEN_REASON = "Someone else booked this time before your email was confirmed."


class BookingError(ValueError):
    """Why something can't be done, in words to show the person."""


# --- Prices -------------------------------------------------------------------


def quote(tutor: User, minutes: int) -> tuple[int, int | None]:
    """(price in cents, hourly rate snapshot). The one place a price is worked out.

    Free mode is always 0. A fixed price for this length wins over the rate.
    """
    profile = tutor.tutor_profile
    if profile is None or profile.payment_mode == "free" or not profile.rate_cents:
        return 0, None
    fixed = (profile.fixed_prices or {}).get(str(minutes))
    if fixed is not None:
        return int(fixed), profile.rate_cents
    return price_for_minutes(profile.rate_cents, minutes), profile.rate_cents


# --- Open times with sessions taken out ---------------------------------------


def busy_times(tutor_id: int, exclude_id: int | None = None) -> list[tuple[datetime, datetime]]:
    """Times already held by confirmed sessions and by requests the tutor can see.

    A request held until the client confirms their email doesn't hold the
    time: the tutor can't see it, so it mustn't quietly fill their week."""
    query = (
        db.select(TutoringSession.starts_at, TutoringSession.ends_at)
        .join(User, User.id == TutoringSession.client_id)
        .where(
            TutoringSession.tutor_id == tutor_id,
            TutoringSession.status.in_(ACTIVE),
            TutoringSession.ends_at > utcnow() - timedelta(days=1),
            (TutoringSession.status == "confirmed") | User.email_verified_at.isnot(None),
        )
    )
    if exclude_id is not None:
        query = query.where(TutoringSession.id != exclude_id)
    return [(row.starts_at, row.ends_at) for row in db.session.execute(query)]


def bookable_slots(tutor: User, minutes: int, exclude_id: int | None = None, now=None):
    today = utc_to_local(now or utcnow(), tutor.timezone).date()
    return availability.open_slots(
        tutor,
        today,
        today + timedelta(days=BOOKING_DAYS - 1),
        minutes,
        busy=busy_times(tutor.id, exclude_id),
        now=now,
    )


def is_open(tutor: User, start: datetime, minutes: int, exclude_id: int | None = None) -> bool:
    day: date = utc_to_local(start, tutor.timezone).date()
    slots = availability.open_slots(tutor, day, day, minutes, busy=busy_times(tutor.id, exclude_id))
    return any(slot.starts_at == start for slot in slots)


# --- Prefilled choices ----------------------------------------------------------


def defaults_for(client: User, tutor: User) -> dict:
    """Last time's choices with this tutor, so booking again takes fewer taps."""
    last = db.session.scalar(
        db.select(TutoringSession)
        .filter_by(tutor_id=tutor.id, client_id=client.id)
        .order_by(TutoringSession.created_at.desc())
    )
    subjects = subject_choices(tutor)
    profile = tutor.tutor_profile
    if last is not None:
        return {
            "minutes": last.duration_minutes if last.duration_minutes in DURATIONS else 60,
            "subject": last.subject if last.subject in subjects else (subjects or [""])[0],
            "learner_id": last.learner_id,
            "mode": last.mode,
        }
    return {
        "minutes": 60,
        "subject": (subjects or [""])[0],
        "learner_id": None,
        "mode": "online" if profile and profile.offers_online else "in_person",
    }


def subject_choices(tutor: User) -> list[str]:
    profile = tutor.tutor_profile
    return [entry.subject.name for entry in profile.subjects] if profile else []


def mode_choices(tutor: User) -> list[str]:
    profile = tutor.tutor_profile
    modes = []
    if profile and profile.offers_online:
        modes.append("online")
    if profile and profile.offers_in_person:
        modes.append("in_person")
    return modes


# --- Requesting ----------------------------------------------------------------


def _lock_tutor(tutor_id: int) -> None:
    """Hold the tutor's row until this change is saved, so two people can't
    both pass the "is this time open?" check at the same moment and book the
    same slot. PostgreSQL waits here; SQLite already allows one writer at a time."""
    db.session.execute(db.select(User.id).where(User.id == tutor_id).with_for_update())


def request_session(
    client: User,
    tutor: User,
    *,
    start: datetime,
    minutes: int,
    subject: str,
    mode: str,
    learner_id: int | None = None,
    topics: str | None = None,
    location_note: str | None = None,
    expected_price_cents: int | None = None,
) -> TutoringSession:
    connection = connections.get_connection(tutor.id, client.id)
    if connection is None or connection.status != "accepted" or not tutor.is_available:
        raise BookingError(f"You need to be connected with {tutor.first_name} to book.")
    if minutes not in DURATIONS:
        raise BookingError("Choose a session length.")
    _lock_tutor(tutor.id)
    if subject not in subject_choices(tutor):
        raise BookingError("Choose one of the tutor's subjects.")
    if mode not in mode_choices(tutor):
        raise BookingError("Choose online or in person.")
    learner = None
    if client.role == "parent":
        learner = db.session.get(Learner, learner_id) if learner_id else None
        if learner is None or learner.parent_id != client.id:
            raise BookingError("Choose which learner this session is for.")
    waiting = db.session.scalar(
        db.select(db.func.count(TutoringSession.id)).where(
            TutoringSession.tutor_id == tutor.id,
            TutoringSession.client_id == client.id,
            TutoringSession.status == "requested",
            TutoringSession.starts_at > utcnow(),
        )
    )
    if waiting >= MAX_OPEN_REQUESTS:
        raise BookingError(
            f"You have {waiting} requests waiting for {tutor.first_name}. "
            "Wait for an answer before asking for more."
        )
    if start <= utcnow() or not is_open(tutor, start, minutes):
        raise BookingError("That time was just booked or is no longer open. Pick another time.")
    price, rate = quote(tutor, minutes)
    if expected_price_cents is not None and expected_price_cents != price:
        raise BookingError("The price changed. Check the new price and request again.")

    session = TutoringSession(
        tutor_id=tutor.id,
        client_id=client.id,
        learner_id=learner.id if learner else None,
        subject=subject,
        starts_at=start,
        ends_at=start + timedelta(minutes=minutes),
        status="requested",
        requested_by=client.id,
        mode=mode,
        meeting_link=(tutor.tutor_profile.default_meeting_link if mode == "online" else None),
        location_note=(location_note or None) if mode == "in_person" else None,
        rate_cents_snapshot=rate,
        price_cents=price,
        topics_requested=(topics or None),
    )
    db.session.add(session)
    db.session.flush()
    track("session.requested", user_id=client.id)
    db.session.commit()
    if client.is_verified:
        _send_to_tutor(session)
    return session


def _send_to_tutor(session: TutoringSession) -> None:
    """Auto-confirm if the tutor turned it on; otherwise ask them to confirm."""
    if session.tutor.tutor_profile.auto_confirm and is_open(
        session.tutor, session.starts_at, session.duration_minutes, exclude_id=session.id
    ):
        session.status = "confirmed"
        track("session.confirmed", user_id=session.tutor_id, auto=True)
        db.session.commit()
        notify("confirmed", session, session.client)
        notify("booked", session, session.tutor)
    else:
        notify("requested", session, session.tutor)


def release_held_requests(client: User) -> None:
    """Requests made before the email was confirmed go to the tutor now."""
    held = db.session.scalars(
        db.select(TutoringSession).where(
            TutoringSession.client_id == client.id,
            TutoringSession.status == "requested",
            TutoringSession.starts_at > utcnow(),
        )
    )
    for session in held:
        if not is_open(
            session.tutor, session.starts_at, session.duration_minutes, exclude_id=session.id
        ):
            # Held requests don't hold the time, so someone else may have taken it.
            session.status = "declined"
            session.cancel_reason = TAKEN_REASON
            db.session.commit()
            notify("declined", session, client)
            continue
        _send_to_tutor(session)


def expire_requests(now: datetime | None = None) -> int:
    """Scheduled job: requests still unanswered close to their start time are
    declined, and the client is told. Safe to run twice (only "requested"
    sessions change)."""
    now = now or utcnow()
    stale = db.session.scalars(
        db.select(TutoringSession).where(
            TutoringSession.status == "requested",
            TutoringSession.starts_at < now + REQUEST_EXPIRY,
        )
    ).all()
    for session in stale:
        session.status = "declined"
        session.cancel_reason = EXPIRED_REASON
        track("session.expired", user_id=session.client_id)
    db.session.commit()
    for session in stale:
        if session.starts_at > now:
            notify("declined", session, session.client)
    return len(stale)


def next_session_times(user: User) -> dict[int, datetime]:
    """When each of this person's tutors (or clients) is next seen, in one
    grouped query: {other person's id: start of the next confirmed session}."""
    mine, other = (
        (TutoringSession.tutor_id, TutoringSession.client_id)
        if user.role == "tutor"
        else (TutoringSession.client_id, TutoringSession.tutor_id)
    )
    rows = db.session.execute(
        db.select(other, db.func.min(TutoringSession.starts_at))
        .where(
            mine == user.id,
            TutoringSession.status == "confirmed",
            TutoringSession.starts_at > utcnow(),
        )
        .group_by(other)
    )
    return {other_id: start for other_id, start in rows}


def visible_to_tutor(session: TutoringSession) -> bool:
    """A request stays hidden from the tutor until the client confirms their email."""
    return session.status != "requested" or session.client.is_verified


# --- Lifecycle ------------------------------------------------------------------


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise BookingError(message)


def confirm(session: TutoringSession, user: User) -> None:
    _require(user.id == session.tutor_id, "Only the tutor can confirm.")
    _require(session.status == "requested", "This session isn't waiting to be confirmed.")
    _require(session.starts_at > utcnow(), "This time has passed.")
    _lock_tutor(session.tutor_id)
    overlap = any(
        s < session.ends_at and session.starts_at < e
        for s, e in _confirmed_times(session.tutor_id, session.id)
    )
    _require(not overlap, "You already have a confirmed session at this time.")
    session.status = "confirmed"
    track("session.confirmed", user_id=user.id)
    db.session.commit()
    notify("confirmed", session, session.client)


def _confirmed_times(tutor_id: int, exclude_id: int):
    rows = db.session.execute(
        db.select(TutoringSession.starts_at, TutoringSession.ends_at).where(
            TutoringSession.tutor_id == tutor_id,
            TutoringSession.status == "confirmed",
            TutoringSession.id != exclude_id,
        )
    )
    return [(r.starts_at, r.ends_at) for r in rows]


def decline(session: TutoringSession, user: User) -> None:
    _require(user.id == session.tutor_id, "Only the tutor can decline.")
    _require(session.status == "requested", "This session isn't waiting for an answer.")
    session.status = "declined"
    track("session.declined", user_id=user.id)
    db.session.commit()
    notify("declined", session, session.client)


def cancel(session: TutoringSession, user: User, reason: str | None = None) -> None:
    """Cancel a future session. Inside the tutor's window, it's a late cancel."""
    _require(session.is_party(user.id), "That isn't your session.")
    _require(session.status in ACTIVE, "This session can't be cancelled.")
    if session.status == "requested":
        _require(user.id == session.client_id, "Decline the request instead.")
    now = utcnow()
    _require(session.starts_at > now, "Sessions can only be cancelled before they start.")
    window = timedelta(hours=session.tutor.tutor_profile.late_cancel_hours)
    session.is_late_cancel = session.status == "confirmed" and session.starts_at - now < window
    session.status = "cancelled"
    session.cancelled_by = user.id
    session.cancelled_at = now
    session.cancel_reason = (reason or "").strip()[:500] or None
    for proposal in session.proposals:
        if proposal.status == "open":
            proposal.status = "withdrawn"
    track("session.cancelled", user_id=user.id, late=session.is_late_cancel)
    db.session.commit()
    notify("cancelled", session, session.other_party(user.id))


def complete(session: TutoringSession, user: User) -> None:
    _require(user.id == session.tutor_id, "Only the tutor can mark a session completed.")
    _require(session.status == "confirmed", "Only confirmed sessions can be completed.")
    _require(session.starts_at <= utcnow(), "You can mark it completed once it has started.")
    session.status = "completed"
    track("session.completed", user_id=user.id)
    db.session.commit()
    from app.services.payments import create_for_completed

    create_for_completed(session)


def no_show(session: TutoringSession, user: User) -> None:
    _require(user.id == session.tutor_id, "Only the tutor can mark a no-show.")
    _require(session.status == "confirmed", "Only confirmed sessions can be marked.")
    _require(session.starts_at <= utcnow(), "You can mark a no-show once it has started.")
    session.status = "no_show"
    track("session.no_show", user_id=user.id)
    db.session.commit()


def save_summary(session: TutoringSession, user: User, text: str) -> None:
    _require(user.id == session.tutor_id, "Only the tutor writes the summary.")
    _require(session.status == "completed", "Write the summary after the session is completed.")
    session.summary = text.strip()[:4000] or None
    db.session.commit()


def save_topics(session: TutoringSession, user: User, text: str) -> None:
    _require(user.id == session.client_id, "Only the client sets topics to cover.")
    _require(session.status in ACTIVE, "This session is no longer active.")
    session.topics_requested = text.strip()[:4000] or None
    db.session.commit()


def save_place(session: TutoringSession, user: User, link: str | None, note: str | None) -> None:
    _require(user.id == session.tutor_id, "Only the tutor sets the meeting link or place.")
    _require(session.status in ACTIVE, "This session is no longer active.")
    if session.mode == "online":
        session.meeting_link = link or None
    else:
        session.location_note = (note or "").strip()[:200] or None
    db.session.commit()


# --- Rescheduling ----------------------------------------------------------------


def propose(session: TutoringSession, user: User, start: datetime) -> RescheduleProposal:
    _require(session.is_party(user.id), "That isn't your session.")
    _require(session.status in ACTIVE, "Only upcoming sessions can be moved.")
    _require(session.starts_at > utcnow(), "This session has already started.")
    _require(session.open_proposal is None, "There's already a new time waiting for an answer.")
    minutes = session.duration_minutes
    _require(
        start > utcnow() and is_open(session.tutor, start, minutes, exclude_id=session.id),
        "That time isn't open. Pick another time.",
    )
    proposal = RescheduleProposal(
        session_id=session.id,
        proposed_by=user.id,
        new_starts_at=start,
        new_ends_at=start + timedelta(minutes=minutes),
        status="open",
    )
    db.session.add(proposal)
    db.session.commit()
    notify("reschedule_proposed", session, session.other_party(user.id), proposal=proposal)
    return proposal


def answer_proposal(proposal: RescheduleProposal, user: User, accept: bool) -> None:
    session = proposal.session
    _require(session.is_party(user.id), "That isn't your session.")
    _require(user.id != proposal.proposed_by, "The other person answers a new time.")
    _require(proposal.status == "open", "This new time was already answered.")
    if accept:
        _lock_tutor(session.tutor_id)
        _require(
            is_open(
                session.tutor,
                proposal.new_starts_at,
                session.duration_minutes,
                exclude_id=session.id,
            ),
            "That time is no longer open. Ask for another time.",
        )
        session.starts_at, session.ends_at = proposal.new_starts_at, proposal.new_ends_at
        proposal.status = "accepted"
        track("session.rescheduled", user_id=user.id)
    else:
        proposal.status = "declined"
    db.session.commit()
    proposer = session.tutor if proposal.proposed_by == session.tutor_id else session.client
    notify(
        "reschedule_accepted" if accept else "reschedule_declined",
        session,
        proposer,
        proposal=proposal,
    )


def withdraw_proposal(proposal: RescheduleProposal, user: User) -> None:
    _require(user.id == proposal.proposed_by, "Only the person who asked can withdraw it.")
    _require(proposal.status == "open", "This new time was already answered.")
    proposal.status = "withdrawn"
    db.session.commit()


def calendar_file(session: TutoringSession, viewer: User) -> str:
    """An .ics file for "Add to Calendar". No private notes or summaries in it."""

    def stamp(moment: datetime) -> str:
        return moment.strftime("%Y%m%dT%H%M%SZ")

    other = session.other_party(viewer.id)
    app_name = current_app.config["APP_NAME"]
    title = f"{session.subject} with {other.display_name}"

    def escape(text: str) -> str:
        # Every kind of line break becomes "\n", so typed text can't start a
        # new line in the file and add fields of its own.
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        return (
            text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
        )

    place = session.meeting_link if session.mode == "online" else session.location_note
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//{app_name}//Sessions//EN",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:session-{session.id}@{app_name.lower()}",
        f"DTSTAMP:{stamp(utcnow())}",
        f"DTSTART:{stamp(session.starts_at)}",
        f"DTEND:{stamp(session.ends_at)}",
        f"SUMMARY:{escape(title)}",
    ]
    if place:
        lines.append(f"LOCATION:{escape(place)}")
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lines) + "\r\n"
