"""Pages for building Tutivo. Registered only in development and tests, never on a real server."""

from flask import Blueprint, render_template

bp = Blueprint("dev", __name__, url_prefix="/dev")


@bp.get("/components")
def components():
    return render_template("dev/components.html")
