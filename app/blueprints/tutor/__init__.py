"""Tutor screens: setup, open times, clients, earnings (Phase 4)."""

from flask import Blueprint

bp = Blueprint("tutor", __name__, url_prefix="/tutor")

from app.blueprints.tutor import routes  # noqa: E402, F401
