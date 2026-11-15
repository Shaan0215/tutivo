"""Signed links for email verification, password reset, and email change.

The token is signed with SECRET_KEY, so nobody can forge or edit one. Each
kind has its own "salt", so a token for one purpose can't be used for another.
Nothing needs to be stored: what makes a token single-use is built into it.
"""

import hashlib

from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.extensions import db
from app.models import User

VERIFY_EMAIL = "verify-email"
RESET_PASSWORD = "reset-password"
CHANGE_EMAIL = "change-email"

MAX_AGE_SECONDS = {
    VERIFY_EMAIL: 7 * 24 * 3600,
    RESET_PASSWORD: 30 * 60,  # TRUST_AND_SAFETY.md §2: 30 minutes
    CHANGE_EMAIL: 24 * 3600,
}


def _serializer(purpose: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=f"tutivo-{purpose}")


def _fingerprint(user: User) -> str:
    """Changes whenever the password or email changes, which invalidates old tokens."""
    raw = f"{user.password_hash}|{user.email}".encode()
    return hashlib.sha256(raw).hexdigest()[:16]


def make_token(purpose: str, user: User, **extra) -> str:
    return _serializer(purpose).dumps({"uid": user.id, "fp": _fingerprint(user), **extra})


def read_token(purpose: str, token: str) -> tuple[User, dict] | None:
    """The user and data in a valid token, or None if it's expired, used, or fake."""
    try:
        data = _serializer(purpose).loads(token, max_age=MAX_AGE_SECONDS[purpose])
    except (BadSignature, SignatureExpired):
        return None
    user = db.session.get(User, data.get("uid"))
    if user is None or user.deactivated_at is not None or data.get("fp") != _fingerprint(user):
        return None
    return user, data
