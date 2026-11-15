"""The admin side of reports, users, and deletions (TRUST_AND_SAFETY.md §8).

Every look at reported message content and every admin action is written to
the audit log. Urgent reports can only be opened by the operator's own admin
account, so the owner (a minor) never reviews that content alone.
"""

from flask import current_app

from app.extensions import db
from app.models import AuditLog, Message, Report, TutoringSession, User
from app.services.email import send_email
from app.utils.timeutil import utcnow

CONTEXT_MESSAGES = 5


class ModerationError(ValueError):
    pass


def audit(actor: User, action: str, target_type: str, target_id: int, **details) -> None:
    db.session.add(
        AuditLog(
            actor_id=actor.id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details or None,
        )
    )
    db.session.commit()


def is_operator(user: User) -> bool:
    operator = (current_app.config.get("OPERATOR_EMAIL") or "").strip().lower()
    return user.role == "admin" and bool(operator) and user.email == operator


def can_open(report: Report, admin: User) -> bool:
    return admin.role == "admin" and (not report.escalated or is_operator(admin))


def queue(status: str = "open") -> list[Report]:
    return list(
        db.session.scalars(
            db.select(Report)
            .filter_by(status=status)
            .order_by(Report.escalated.desc(), Report.created_at.desc())
        )
    )


def context_for(report: Report, admin: User) -> dict:
    """Just enough to decide. Looking at message content is logged."""
    context: dict = {"reporter": None, "reported": None}
    if report.reporter_id:
        context["reporter"] = db.session.get(User, report.reporter_id)
    if report.reported_user_id:
        context["reported"] = db.session.get(User, report.reported_user_id)
    if report.target_type == "message":
        message = db.session.get(Message, report.target_id)
        if message is not None:
            around = db.session.scalars(
                db.select(Message)
                .where(
                    Message.conversation_id == message.conversation_id,
                    Message.id.between(
                        message.id - CONTEXT_MESSAGES * 3, message.id + CONTEXT_MESSAGES * 3
                    ),
                )
                .order_by(Message.id)
            ).all()
            index = next((i for i, m in enumerate(around) if m.id == message.id), 0)
            context["message"] = message
            context["thread"] = around[
                max(0, index - CONTEXT_MESSAGES) : index + CONTEXT_MESSAGES + 1
            ]
            audit(admin, "admin.viewed_reported_messages", "report", report.id)
    elif report.target_type == "session":
        context["session"] = db.session.get(TutoringSession, report.target_id)
    return context


def act(report: Report, admin: User, action: str, note: str | None = None) -> None:
    if not can_open(report, admin):
        raise ModerationError("Only the operator can act on urgent reports.")
    if report.status != "open" and action != "reopen":
        raise ModerationError("This report is already closed.")
    reported = db.session.get(User, report.reported_user_id) if report.reported_user_id else None
    if action == "dismiss":
        report.status = "dismissed"
    elif action == "warn":
        if reported is None:
            raise ModerationError("There's nobody to warn.")
        app_name = current_app.config["APP_NAME"]
        send_email(
            reported.email,
            f"A warning about your {app_name} account",
            f"Hi {reported.first_name},\n\nSomething you did on {app_name} was reported, and "
            "after a review it goes against the Community Guidelines.\n\n"
            + (f"{note.strip()}\n\n" if note and note.strip() else "")
            + "Please keep things respectful and about tutoring. Repeated problems can lead "
            "to the account being closed.",
        )
        report.status = "actioned"
    elif action == "deactivate":
        if reported is None:
            raise ModerationError("There's no account to deactivate.")
        set_active(reported, admin, active=False, log=False)
        report.status = "actioned"
    elif action == "remove_message":
        message = (
            db.session.get(Message, report.target_id) if report.target_type == "message" else None
        )
        if message is None:
            raise ModerationError("Only messages can be removed.")
        message.body = ""
        report.status = "actioned"
    elif action == "reopen":
        report.status = "open"
    else:
        raise ModerationError("Unknown action.")
    db.session.commit()
    audit(admin, f"report.{action}", "report", report.id)


def set_active(user: User, admin: User, *, active: bool, log: bool = True) -> None:
    if user.role == "admin":
        raise ModerationError("Admin accounts are changed from the command line.")
    if active:
        user.deactivated_at = None
    else:
        user.deactivated_at = utcnow()
        user.session_version += 1  # signed out everywhere
    db.session.commit()
    if log:
        audit(admin, "user.reactivated" if active else "user.deactivated", "user", user.id)


def find_users(query: str) -> list[User]:
    query = (query or "").strip().lower()
    if len(query) < 3:
        return []
    return list(
        db.session.scalars(
            db.select(User).where(User.email.contains(query)).order_by(User.email).limit(25)
        )
    )
