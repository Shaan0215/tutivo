from flask import abort, render_template, send_file
from flask_login import current_user

from app.blueprints.public import bp
from app.extensions import db
from app.models import TutorProfile, User
from app.services import photos


@bp.get("/")
def index():
    return render_template("public/index.html")


@bp.get("/terms")
def terms():
    return render_template("public/legal_draft.html", page_title="Terms of Service")


@bp.get("/privacy")
def privacy():
    return render_template("public/legal_draft.html", page_title="Privacy Policy")


@bp.get("/t/<slug>")
def tutor_profile(slug):
    profile = db.session.scalar(db.select(TutorProfile).filter_by(slug=slug.lower()))
    if profile is None or profile.user.deactivated_at is not None:
        abort(404)
    return render_template("public/tutor_profile.html", profile=profile, tutor=profile.user)


@bp.get("/media/<key>")
def media(key):
    """Profile photos. Tutors' photos are public (their profile is). Other
    people's photos are shown to themselves, and to connected users from 4b."""
    if not photos.is_valid_key(key):
        abort(404)
    owner = db.session.scalar(db.select(User).filter_by(photo_key=key))
    if owner is None or owner.deactivated_at is not None:
        abort(404)
    is_self = current_user.is_authenticated and current_user.id == owner.id
    if owner.role != "tutor" and not is_self:
        abort(404)
    path = photos.photo_path(key)
    if path is None:
        abort(404)
    response = send_file(path, mimetype="image/webp", max_age=86400)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
