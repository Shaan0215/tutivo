"""Booking and the session page (Phase 4d)."""

from flask import Blueprint

bp = Blueprint("sessions", __name__, url_prefix="/sessions")

from app.blueprints.sessions import routes  # noqa: E402, F401
