from flask import render_template

from app.blueprints.public import bp


@bp.get("/")
def index():
    return render_template("public/index.html")


@bp.get("/terms")
def terms():
    return render_template("public/legal_draft.html", page_title="Terms of Service")


@bp.get("/privacy")
def privacy():
    return render_template("public/legal_draft.html", page_title="Privacy Policy")
