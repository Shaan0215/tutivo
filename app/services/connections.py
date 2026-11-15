"""Connections between tutors and clients, and tutors' invite links.

Rules (PLAN.md §0 and TRUST_AND_SAFETY.md §4 and §8):
- Only students and parents connect to tutors.
- An invite link connects at once. A request from search waits for the tutor.
- Nobody can accept a request they sent.
- Tutors under 18 are reached only through their invite link (D4).
- Students aged 13 to 17 may request adult tutors only while
  TEEN_SEARCH_ENABLED is on (D11).
"""

import hashlib
import secrets

from flask import current_app
from sqlalchemy import or_

from app.extensions import db
from app.models import Connection, Invite, User
from app.models.user import TEEN
from app.services.events import track
from app.utils.timeutil import utcnow

CLIENT_ROLES = ("student", "parent")


class ConnectError(ValueError):
    """Why a connection can't be made, in words to show the person."""


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --- Invite links -----------------------------------------------------------


def link_invite(tutor: User) -> Invite:
    """The tutor's current reusable invite link, made on first use."""
    invite = db.session.scalar(
        db.select(Invite)
        .filter_by(tutor_id=tutor.id, email=None, revoked_at=None)
        .order_by(Invite.id.desc())
    )
    return invite or new_link_invite(tutor)


def new_link_invite(tutor: User) -> Invite:
    """Make a new link and switch off the old one."""
    now = utcnow()
    for old in db.session.scalars(
        db.select(Invite).filter_by(tutor_id=tutor.id, email=None, revoked_at=None)
    ):
        old.revoked_at = now
    token = secrets.token_urlsafe(32)
    invite = Invite(tutor_id=tutor.id, token=token, token_hash=hash_token(token))
    db.session.add(invite)
    db.session.commit()
    return invite


def find_invite(token: str) -> Invite | None:
    """A working invite for this token, or None."""
    if not token or len(token) > 100:
        return None
    invite = db.session.scalar(db.select(Invite).filter_by(token_hash=hash_token(token)))
    if invite is None or invite.revoked_at is not None:
        return None
    if invite.expires_at is not None and invite.expires_at < utcnow():
        return None
    if invite.tutor.deactivated_at is not None or invite.tutor.role != "tutor":
        return None
    return invite


# --- Connections --------------------------------------------------------------


def get_connection(tutor_id: int, client_id: int) -> Connection | None:
    return db.session.scalar(
        db.select(Connection).filter_by(tutor_id=tutor_id, client_id=client_id)
    )


def are_connected(user_a: int, user_b: int) -> bool:
    return (
        db.session.scalar(
            db.select(Connection.id).where(
                Connection.status == "accepted",
                or_(
                    (Connection.tutor_id == user_a) & (Connection.client_id == user_b),
                    (Connection.tutor_id == user_b) & (Connection.client_id == user_a),
                ),
            )
        )
        is not None
    )


def connect_via_invite(invite: Invite, client: User) -> Connection:
    """Connect a student or parent to the tutor who sent the invite."""
    if client.role not in CLIENT_ROLES:
        raise ConnectError("Invite links are for students and families.")
    if client.id == invite.tutor_id:
        raise ConnectError("That's your own invite link.")
    from app.services.safety import is_blocked

    if is_blocked(client.id, invite.tutor_id):
        raise ConnectError("This invite isn't available.")
    connection = get_connection(invite.tutor_id, client.id)
    now = utcnow()
    if connection is None:
        connection = Connection(
            tutor_id=invite.tutor_id,
            client_id=client.id,
            requested_by=client.id,
            source="invite",
        )
        db.session.add(connection)
    elif connection.status == "accepted":
        return connection
    connection.status = "accepted"
    connection.source = "invite"
    connection.responded_at = now
    connection.ended_at = None
    if invite.email:
        invite.accepted_by, invite.accepted_at = client.id, now
    db.session.flush()
    track("connection.accepted", user_id=client.id, source="invite")
    db.session.commit()
    return connection


def can_request(client: User, tutor: User) -> str | None:
    """None if the client may send this tutor a request, otherwise the reason."""
    if client.role not in CLIENT_ROLES:
        return "Only students and parents can send requests to tutors."
    from app.services.safety import is_blocked

    if (
        tutor.role != "tutor"
        or tutor.deactivated_at is not None
        or tutor.tutor_profile is None
        or is_blocked(client.id, tutor.id)
    ):
        return "That tutor isn't available."
    if not tutor.is_adult():
        return f"Ask {tutor.first_name} for their invite link to connect."
    if client.age_group() == TEEN and not current_app.config["TEEN_SEARCH_ENABLED"]:
        return f"Ask {tutor.first_name} for their invite link to connect."
    if not client.is_verified:
        return "Confirm your email address first. We sent you a link."
    existing = get_connection(tutor.id, client.id)
    if existing is not None:
        return {
            "accepted": "You're already connected.",
            "pending": "Your request is waiting for an answer.",
            "declined": f"{tutor.first_name} didn't accept your request.",
        }.get(existing.status)
    return None


def request_connection(client: User, tutor: User) -> Connection:
    reason = can_request(client, tutor)
    if reason:
        raise ConnectError(reason)
    connection = get_connection(tutor.id, client.id)
    if connection is None:
        connection = Connection(tutor_id=tutor.id, client_id=client.id)
        db.session.add(connection)
    connection.status = "pending"
    connection.requested_by = client.id
    connection.source = "search"
    connection.responded_at = None
    connection.ended_at = None
    db.session.flush()
    track("connection.requested", user_id=client.id)
    db.session.commit()
    return connection


def respond(connection: Connection, user: User, accept: bool) -> None:
    """The tutor accepts or declines. The person who asked can never answer."""
    if connection.status != "pending":
        raise ConnectError("This request was already answered.")
    if user.id == connection.requested_by or user.id != connection.tutor_id:
        raise ConnectError("You can't answer your own request.")
    connection.status = "accepted" if accept else "declined"
    connection.responded_at = utcnow()
    track("connection.accepted" if accept else "connection.declined", user_id=user.id)
    db.session.commit()


def end(connection: Connection, user: User) -> None:
    if user.id not in (connection.tutor_id, connection.client_id):
        raise ConnectError("That isn't your connection.")
    if connection.status == "pending" and user.id == connection.requested_by:
        # Withdrawing a request removes it, so it can be sent again later.
        db.session.delete(connection)
    else:
        connection.status = "ended"
        connection.ended_at = utcnow()
    track("connection.ended", user_id=user.id)
    db.session.commit()


def connections_for(user: User, *statuses: str) -> list[Connection]:
    column = Connection.tutor_id if user.role == "tutor" else Connection.client_id
    query = db.select(Connection).where(column == user.id)
    if statuses:
        query = query.where(Connection.status.in_(statuses))
    return list(db.session.scalars(query.order_by(Connection.updated_at.desc())))
