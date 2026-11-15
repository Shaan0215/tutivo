"""Settings, data download, account deletion (Phases 2 and 6)."""

from flask import Blueprint

bp = Blueprint("account", __name__, url_prefix="/account")

from app.blueprints.account import routes  # noqa: E402, F401
