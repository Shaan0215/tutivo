"""Emails about sessions: requested, confirmed, declined, cancelled, rescheduled.

Plain text for now. Designed templates, preferences, and unsubscribe links
arrive in Phase 5. Times are shown in the recipient's own time zone, with the
zone added when the two people are in different zones (DESIGN.md §9).
"""

from flask import current_app

from app.services.email import external_url, send_email
from app.utils.money import format_cents_prose
from app.utils.timeutil import format_session_time


def _when(session, recipient, starts=None, ends=None) -> str:
    other = session.other_party(recipient.id)
    return format_session_time(
        starts or session.starts_at,
        ends or session.ends_at,
        recipient.timezone,
        other.timezone,
    )


def notify(kind: str, session, recipient, proposal=None) -> None:
    app_name = current_app.config["APP_NAME"]
    other = session.other_party(recipient.id)
    who = other.display_name
    if session.learner is not None:
        who_for = f" for {session.learner.first_name}"
    else:
        who_for = ""
    when = _when(session, recipient)
    link = external_url("sessions.detail", session_id=session.id)
    price = ""
    if session.price_cents:
        price = f"\nPrice: {format_cents_prose(session.price_cents)}"

    subjects = {
        "requested": f"{who} requested a session",
        "booked": f"New session booked with {who}",
        "confirmed": f"Confirmed: {session.subject} with {who}",
        "declined": f"{who} couldn't take your session request",
        "cancelled": f"Cancelled: {session.subject} with {who}",
        "reschedule_proposed": f"{who} asked to move your session",
        "reschedule_accepted": f"New time confirmed with {who}",
        "reschedule_declined": f"{who} kept the original time",
    }
    bodies = {
        "requested": f"{who} asked for a {session.subject} session{who_for}.\n\n{when}{price}\n\n"
        f"Confirm or decline: {link}",
        "booked": f"{who} booked a {session.subject} session{who_for}. It was confirmed "
        f"automatically.\n\n{when}{price}\n\nDetails: {link}",
        "confirmed": f"Your {session.subject} session with {who}{who_for} is confirmed.\n\n"
        f"{when}{price}\n\nDetails and Add to Calendar: {link}",
        "declined": f"{who} couldn't take the {session.subject} session you asked for "
        f"({when}). Try another time: {link}",
        "cancelled": f"{who} cancelled the {session.subject} session{who_for}.\n\n{when}"
        + (f"\nReason: {session.cancel_reason}" if session.cancel_reason else "")
        + (
            "\nThis was a late cancellation under the tutor's policy."
            if session.is_late_cancel
            else ""
        )
        + f"\n\nDetails: {link}",
    }
    if proposal is not None:
        new_when = _when(session, recipient, proposal.new_starts_at, proposal.new_ends_at)
        bodies["reschedule_proposed"] = (
            f"{who} asked to move your {session.subject} session.\n\nNow: {when}\n"
            f"Proposed: {new_when}\n\nAccept or decline: {link}"
        )
        bodies["reschedule_accepted"] = (
            f"{who} accepted the new time for your {session.subject} session.\n\n"
            f"{new_when}\n\nDetails: {link}"
        )
        bodies["reschedule_declined"] = (
            f"{who} kept the original time for your {session.subject} session.\n\n"
            f"{when}\n\nDetails: {link}"
        )
    footer = (
        f"\n\nYou're receiving this because you have a {app_name} account. "
        "Email settings arrive soon."
    )
    send_email(recipient.email, subjects[kind], bodies[kind] + footer)
