"""Blocking and reporting (TRUST_AND_SAFETY.md §8)."""

from flask import current_app
from sqlalchemy import or_

from app.extensions import db
from app.models import Block, Connection, Report, User
from app.models.user import ADULT, TEEN
from app.services.email import send_email
from app.services.events import track
from app.utils.timeutil import utcnow

REPORT_CATEGORIES = [
    ("harassment", "Harassment or bullying"),
    ("sexual", "Sexual or inappropriate content"),
    ("threats", "Threats or violence"),
    ("self_harm", "Someone may hurt themselves"),
    ("minor_safety", "An adult acting inappropriately with someone under 18"),
    ("spam", "Spam or a scam"),
    ("other", "Something else"),
]
# These go straight to the operator (the owner's parent), never to the owner alone.
ESCALATE = {"sexual", "threats", "self_harm", "minor_safety"}


def is_blocked(user_a: int, user_b: int) -> bool:
    """True if either person has blocked the other."""
    return (
        db.session.scalar(
            db.select(Block.id).where(
                or_(
                    (Block.blocker_id == user_a) & (Block.blocked_id == user_b),
                    (Block.blocker_id == user_b) & (Block.blocked_id == user_a),
                )
            )
        )
        is not None
    )


def block(blocker: User, blocked: User) -> None:
    """The blocked person can't message, request, or book. Any connection ends
    quietly: they see "unavailable", never "you were blocked"."""
    if blocker.id == blocked.id or is_blocked_by(blocker.id, blocked.id):
        return
    db.session.add(Block(blocker_id=blocker.id, blocked_id=blocked.id))
    for connection in db.session.scalars(
        db.select(Connection).where(
            or_(
                (Connection.tutor_id == blocker.id) & (Connection.client_id == blocked.id),
                (Connection.tutor_id == blocked.id) & (Connection.client_id == blocker.id),
            )
        )
    ):
        connection.status = "ended"
        connection.ended_at = utcnow()
    track("user.blocked", user_id=blocker.id)
    db.session.commit()


def is_blocked_by(blocker_id: int, blocked_id: int) -> bool:
    return (
        db.session.scalar(
            db.select(Block.id).filter_by(blocker_id=blocker_id, blocked_id=blocked_id)
        )
        is not None
    )


def unblock(blocker: User, blocked_id: int) -> None:
    row = db.session.scalar(
        db.select(Block).filter_by(blocker_id=blocker.id, blocked_id=blocked_id)
    )
    if row is not None:
        db.session.delete(row)
        db.session.commit()


def blocked_people(user: User) -> list[Block]:
    return list(db.session.scalars(db.select(Block).filter_by(blocker_id=user.id)))


def should_escalate(category: str, reporter: User, reported: User | None) -> bool:
    if category in ESCALATE:
        return True
    if reported is None:
        return False
    groups = {reporter.age_group(), reported.age_group()}
    return ADULT in groups and TEEN in groups  # any report between an adult and a teen


def report(
    reporter: User,
    *,
    target_type: str,
    target_id: int,
    reported: User | None,
    category: str,
    note: str | None,
) -> Report:
    escalated = should_escalate(category, reporter, reported)
    entry = Report(
        reporter_id=reporter.id,
        reported_user_id=reported.id if reported else None,
        target_type=target_type,
        target_id=target_id,
        category=category,
        note=(note or "").strip()[:1000] or None,
        escalated=escalated,
    )
    db.session.add(entry)
    db.session.flush()
    track("report.created", user_id=reporter.id, category=category, escalated=escalated)
    db.session.commit()
    operator = current_app.config.get("OPERATOR_EMAIL")
    if escalated and operator:
        # Ids only: the operator opens the admin page (Phase 6) to see the content.
        send_email(
            operator,
            f"Urgent report #{entry.id} on {current_app.config['APP_NAME']}",
            f"A report needs your attention.\n\nReport: #{entry.id}\nCategory: "
            f"{dict(REPORT_CATEGORIES)[category]}\nWhat was reported: {target_type} "
            f"#{target_id}\nReporter: user #{reporter.id}\nReported: user "
            f"#{reported.id if reported else 'unknown'}\n\nIf someone is in danger, call 911. "
            "docs/OPERATIONS.md says when to contact the police or the NCMEC CyberTipline.",
        )
    elif escalated:
        current_app.logger.warning("Escalated report %s but OPERATOR_EMAIL isn't set", entry.id)
    return entry
