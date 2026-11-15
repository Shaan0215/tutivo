"""Public pages anyone can see: landing, legal pages, tutor profiles, search."""

from flask import Blueprint

bp = Blueprint("public", __name__)

from app.blueprints.public import routes  # noqa: E402, F401
