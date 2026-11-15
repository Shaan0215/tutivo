"""Download my data and Delete my account (TRUST_AND_SAFETY.md §6). Phase 6a.

Deletion has a 14-day grace period. After that, the scheduled job removes the
person's data. The account row itself is kept as an empty placeholder
("Former client" or "Former tutor") with no email, name, birth date, photo, or
password, because the other person's sessions and payment records point at it
and they still need those for their own bookkeeping (§6: "anonymizes sessions
and payment records the other party still needs").
"""

import secrets
from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy import or_

from app.extensions import db
from app.models import (
    AuditLog,
    AvailabilityBlock,
    AvailabilityRule,
    Block,
    Connection,
    Conversation,
    Feedback,
    Invite,
    Learner,
    Message,
    Payment,
    TutoringSession,
    TutorProfile,
    User,
)
from app.services import photos
from app.services.email import send_email
from app.services.events import track
from app.utils.timeutil import utcnow

GRACE = timedelta(days=14)
DELETED_DOMAIN = "deleted.invalid"
PENDING_PAYMENT = ("scheduled", "flagged", "processing", "disputed")


def _iso(moment: datetime | None) -> str | None:
    return moment.isoformat() if moment else None


# --- Download my data -------------------------------------------------------------


def export_data(user: User) -> dict:
    """Everything Tutivo holds about this person, as plain data."""
    profile = user.tutor_profile
    data = {
        "exported_at": utcnow().isoformat(),
        "account": {
            "email": user.email,
            "role": user.role,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "timezone": user.timezone,
            "birth_month": user.birth_month,
            "birth_year": user.birth_year,
            "email_verified_at": _iso(user.email_verified_at),
            "accepted_terms_version": user.accepted_terms_version,
            "accepted_terms_at": _iso(user.accepted_terms_at),
            "theme_preference": user.theme_preference,
            "has_photo": bool(user.photo_key),
            "created_at": _iso(user.created_at),
        },
    }
    if profile is not None:
        data["tutor_profile"] = {
            "slug": profile.slug,
            "headline": profile.headline,
            "bio": profile.bio,
            "subjects": [{"subject": e.subject.name, "level": e.level} for e in profile.subjects],
            "payment_mode": profile.payment_mode,
            "rate_cents": profile.rate_cents,
            "fixed_prices": profile.fixed_prices,
            "payment_methods": profile.payment_methods,
            "offers_online": profile.offers_online,
            "offers_in_person": profile.offers_in_person,
            "city": profile.city,
            "region": profile.region,
            "zip": profile.zip,
            "listed_in_search": profile.listed_in_search,
            "cancellation_policy_text": profile.cancellation_policy_text,
            "late_cancel_hours": profile.late_cancel_hours,
            "default_meeting_link": profile.default_meeting_link,
            "min_notice_hours": profile.min_notice_hours,
            "buffer_minutes": profile.buffer_minutes,
        }
        data["open_times"] = [
            {"weekday": r.weekday, "start_minute": r.start_minute, "end_minute": r.end_minute}
            for r in db.session.scalars(db.select(AvailabilityRule).filter_by(tutor_id=user.id))
        ]
    data["learners"] = [
        {"first_name": lr.first_name, "grade_level": lr.grade_level, "notes": lr.notes}
        for lr in db.session.scalars(db.select(Learner).filter_by(parent_id=user.id))
    ]
    data["connections"] = [
        {
            "with": c.other_party(user.id).display_name,
            "status": c.status,
            "source": c.source,
            # Private notes belong to the tutor who wrote them.
            **({"your_private_notes": c.tutor_notes} if c.tutor_id == user.id else {}),
            "created_at": _iso(c.created_at),
        }
        for c in db.session.scalars(
            db.select(Connection).where(
                or_(Connection.tutor_id == user.id, Connection.client_id == user.id)
            )
        )
    ]
    sessions = db.session.scalars(
        db.select(TutoringSession)
        .where(or_(TutoringSession.tutor_id == user.id, TutoringSession.client_id == user.id))
        .order_by(TutoringSession.starts_at)
    )
    data["sessions"] = [
        {
            "with": s.other_party(user.id).display_name,
            "learner": s.learner.first_name if s.learner else None,
            "subject": s.subject,
            "starts_at": _iso(s.starts_at),
            "ends_at": _iso(s.ends_at),
            "status": s.status,
            "mode": s.mode,
            "price_cents": s.price_cents,
            "topics_requested": s.topics_requested,
            "summary": s.summary,
            "location_note": s.location_note,
            "is_late_cancel": s.is_late_cancel,
            "payment": (
                {"amount_cents": s.payment.amount_cents, "status": s.payment.status}
                if s.payment
                else None
            ),
        }
        for s in sessions
    ]
    conversations = db.session.scalars(
        db.select(Conversation).where(
            or_(Conversation.user_a_id == user.id, Conversation.user_b_id == user.id)
        )
    )
    data["messages"] = [
        {
            "with": conversation.other(user.id).display_name,
            "messages": [
                {
                    "from": "you" if m.sender_id == user.id else "them",
                    "body": m.body,
                    "sent_at": _iso(m.created_at),
                }
                for m in db.session.scalars(
                    db.select(Message)
                    .filter_by(conversation_id=conversation.id)
                    .order_by(Message.id)
                )
            ],
        }
        for conversation in conversations
    ]
    data["blocked"] = [
        b.blocked.display_name
        for b in db.session.scalars(db.select(Block).filter_by(blocker_id=user.id))
    ]
    data["notification_preferences"] = {"note": "Email preferences arrive with Phase 5."}
    return data


# --- Delete my account ---------------------------------------------------------------


def deletion_blockers(user: User) -> list[str]:
    """Things that must be settled first (§6: no deleting with a charge pending)."""
    pending = db.session.scalars(
        db.select(Payment).where(
            or_(Payment.tutor_id == user.id, Payment.payer_id == user.id),
            Payment.status.in_(PENDING_PAYMENT),
        )
    ).all()
    return [
        f"A {p.status} card payment for {p.session.subject} on "
        f"{p.session.starts_at:%b} {p.session.starts_at.day}"
        for p in pending
    ]


def deletion_date(user: User) -> datetime | None:
    return user.deletion_requested_at + GRACE if user.deletion_requested_at else None


def request_deletion(user: User) -> None:
    if deletion_blockers(user):
        raise ValueError("Settle the pending payments first.")
    user.deletion_requested_at = utcnow()
    user.session_version += 1  # signs out every device
    track("account.deletion_requested", user_id=user.id)
    db.session.commit()
    when = deletion_date(user)
    send_email(
        user.email,
        f"Your {current_app.config['APP_NAME']} account will be deleted",
        f"Hi {user.first_name},\n\nYour account is scheduled for deletion on "
        f"{when:%B} {when.day}, {when.year}. Until then, you can sign in and tap "
        f'"Keep my account" to cancel.\n\nThis is a security email, so it can\'t be turned off.',
    )


def cancel_deletion(user: User) -> None:
    user.deletion_requested_at = None
    track("account.deletion_cancelled", user_id=user.id)
    db.session.commit()


def is_deleted(user: User) -> bool:
    return user.email.endswith("@" + DELETED_DOMAIN)


def erase(user: User) -> None:
    """Remove the person's data for good. Called by the scheduled job."""
    now = utcnow()
    user_id = user.id

    # Future sessions are cancelled, and the other person is told.
    from app.services.session_emails import notify

    upcoming = db.session.scalars(
        db.select(TutoringSession).where(
            or_(TutoringSession.tutor_id == user_id, TutoringSession.client_id == user_id),
            TutoringSession.status.in_(("requested", "confirmed")),
            TutoringSession.starts_at > now,
        )
    ).all()
    for session in upcoming:
        session.status = "cancelled"
        session.cancelled_by = user_id
        session.cancelled_at = now
        session.cancel_reason = "The account was deleted."
    db.session.flush()
    for session in upcoming:
        notify("cancelled", session, session.other_party(user_id))

    # Messages they sent become "Message deleted".
    for message in db.session.scalars(db.select(Message).filter_by(sender_id=user_id)):
        message.body = ""
    # Sessions keep what the other person needs, minus personal details.
    for session in db.session.scalars(
        db.select(TutoringSession).where(
            or_(TutoringSession.tutor_id == user_id, TutoringSession.client_id == user_id)
        )
    ):
        session.learner_id = None
        session.location_note = None
        if session.client_id == user_id:
            session.topics_requested = None
    # Their own records go.
    for model, column in (
        (Learner, Learner.parent_id),
        (AvailabilityRule, AvailabilityRule.tutor_id),
        (AvailabilityBlock, AvailabilityBlock.tutor_id),
        (Invite, Invite.tutor_id),
        (Block, Block.blocker_id),
        (Block, Block.blocked_id),
        (Feedback, Feedback.user_id),
    ):
        for row in db.session.scalars(db.select(model).where(column == user_id)):
            db.session.delete(row)
    for connection in db.session.scalars(
        db.select(Connection).where(
            or_(Connection.tutor_id == user_id, Connection.client_id == user_id)
        )
    ):
        connection.status = "ended"
        connection.ended_at = connection.ended_at or now
        # The tutor's notes go whoever is deleted: they're about the client.
        connection.tutor_notes = None
    profile = db.session.get(TutorProfile, user_id)
    if profile is not None:
        db.session.delete(profile)
    photos.delete_photo(user.photo_key)

    # The placeholder row: nothing personal left.
    user.email = f"deleted-{user_id}@{DELETED_DOMAIN}"
    user.first_name = "Former"
    user.last_name = "tutor" if user.role == "tutor" else "client"
    user.password_hash = "!" + secrets.token_hex(32)  # can never match a password
    user.photo_key = None
    user.birth_month = user.birth_year = None
    user.email_verified_at = None
    user.accepted_terms_version = user.accepted_terms_at = None
    user.deactivated_at = user.deactivated_at or now
    user.session_version += 1
    db.session.add(AuditLog(action="account.deleted", target_type="user", target_id=user_id))
    db.session.commit()


def process_deletions(now: datetime | None = None) -> int:
    """The scheduled job. Safe to run twice: erased accounts are skipped."""
    now = now or utcnow()
    due = db.session.scalars(
        db.select(User).where(
            User.deletion_requested_at.isnot(None),
            User.deletion_requested_at <= now - GRACE,
            User.email.notlike(f"%@{DELETED_DOMAIN}"),
        )
    ).all()
    count = 0
    for user in due:
        if deletion_blockers(user):
            continue  # waits until the payment is settled
        erase(user)
        count += 1
    return count
