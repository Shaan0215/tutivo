"""Authorization helpers: who may see or change what.

Rule: if someone asks for a record that isn't theirs, they get the same 404
("not found") as for a record that doesn't exist, so record ids don't leak.
"""

from functools import wraps

from flask import abort, flash, redirect, url_for
from flask_login import current_user, login_required


def role_required(*roles: str):
    """Signed in, with one of these roles. Anyone else gets a 404."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(404)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def verified_required(view):
    """Signed in with a verified email (messaging, autopay, invites)."""

    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.email_verified_at is None:
            flash("Confirm your email address first. We sent you a link.", "info")
            return redirect(url_for("account.settings"))
        return view(*args, **kwargs)

    return wrapped


def get_or_404(model, record_id: int, *, allowed) -> object:
    """Load a record, or 404 if it doesn't exist or `allowed(record)` is false.

    session = get_or_404(Session, session_id, allowed=lambda s: is_party(s, current_user))
    """
    from app.extensions import db

    record = db.session.get(model, record_id)
    if record is None or not allowed(record):
        abort(404)
    return record
