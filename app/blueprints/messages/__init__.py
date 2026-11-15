"""Conversations between connected users (Phase 4f)."""

from flask import Blueprint

bp = Blueprint("messages", __name__, url_prefix="/messages")

from app.blueprints.messages import routes  # noqa: E402, F401
