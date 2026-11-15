"""Sign up, sign in, sign out, password reset (Phase 2)."""

from flask import Blueprint

bp = Blueprint("auth", __name__, url_prefix="/auth")

from app.blueprints.auth import routes  # noqa: E402, F401
