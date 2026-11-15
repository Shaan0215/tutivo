"""Student and parent screens (Phase 4)."""

from flask import Blueprint

bp = Blueprint("client", __name__, url_prefix="/my")

from app.blueprints.client import routes  # noqa: E402, F401
