from flask import (
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from flask_login import current_user

from app.blueprints.public import bp
from app.extensions import db, limiter
from app.forms import ButtonForm
from app.models import TutorProfile, User
from app.services import availability, connections, legal, photos
from app.services.events import track

INVITE_SESSION_KEY = "invite_token"


@bp.get("/healthz")
@limiter.exempt
def healthz():
    """For the uptime check: the app is up and can reach its database."""
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        current_app.logger.exception("Health check failed")
        return {"status": "error"}, 503
    return {"status": "ok"}


@bp.get("/")
def index():
    return render_template("public/index.html")


def _legal(slug):
    page = legal.load(slug)
    return render_template("public/legal.html", page=page, body=legal.render(page))


def _add_legal_route(slug):
    bp.add_url_rule(f"/{slug}", slug, lambda: _legal(slug), methods=["GET"])


# /privacy, /terms, /refunds, /cookies, /guidelines, /accessibility, /about, /contact
for _slug in legal.PAGES:
    _add_legal_route(_slug)


@bp.get("/t/<slug>")
def tutor_profile(slug):
    profile = db.session.scalar(db.select(TutorProfile).filter_by(slug=slug.lower()))
    if profile is None or not profile.user.is_available:
        abort(404)
    tutor = profile.user
    connection = None
    request_blocked = None
    if current_user.is_authenticated and current_user.role in connections.CLIENT_ROLES:
        connection = connections.get_connection(tutor.id, current_user.id)
        if connection is None or connection.status == "ended":
            request_blocked = connections.can_request(current_user, tutor)
    return render_template(
        "public/tutor_profile.html",
        profile=profile,
        tutor=tutor,
        connection=connection,
        request_blocked=request_blocked,
        has_open_times=bool(availability.rules_for(tutor.id)),
    )


@bp.get("/i/<token>")
def invite(token):
    found = connections.find_invite(token)
    if found is None:
        return render_template("public/invite_invalid.html"), 404
    if not current_user.is_authenticated:
        # Remembered through signup or sign-in, then used to connect.
        session[INVITE_SESSION_KEY] = token
    connection = None
    if current_user.is_authenticated and current_user.role in connections.CLIENT_ROLES:
        connection = connections.get_connection(found.tutor_id, current_user.id)
    return render_template(
        "public/invite.html",
        invite=found,
        tutor=found.tutor,
        profile=found.tutor.tutor_profile,
        connection=connection,
        button_form=ButtonForm(formdata=None),
    )


@bp.post("/i/<token>/connect")
def accept_invite(token):
    found = connections.find_invite(token)
    if found is None:
        abort(404)
    if not current_user.is_authenticated:
        session[INVITE_SESSION_KEY] = token
        return redirect(url_for("auth.login"))
    if ButtonForm().validate_on_submit():
        try:
            connections.connect_via_invite(found, current_user._get_current_object())
        except connections.ConnectError as error:
            flash(str(error), "error")
            return redirect(url_for("public.invite", token=token))
        flash(f"You're connected with {found.tutor.first_name}.", "success")
    return redirect(url_for("client.tutors"))


@bp.get("/media/<key>")
def media(key):
    """Profile photos. Tutors' photos are public (their profile is). Other
    people's photos are shown only to themselves and the people they're
    connected with."""
    if not photos.is_valid_key(key):
        abort(404)
    owner = db.session.scalar(db.select(User).filter_by(photo_key=key))
    if owner is None or owner.deactivated_at is not None:
        abort(404)
    if owner.role != "tutor":
        allowed = current_user.is_authenticated and (
            current_user.id == owner.id or connections.are_connected(current_user.id, owner.id)
        )
        if not allowed:
            abort(404)
    path = photos.photo_path(key)
    if path is None:
        abort(404)
    response = send_file(path, mimetype="image/webp", max_age=86400)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@bp.route("/feedback", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def feedback():
    from app.models import Feedback

    sent = False
    error = None
    page = (request.args.get("from") or request.form.get("from") or "")[:200]
    if not page.startswith("/"):
        page = ""
    if request.method == "POST" and ButtonForm().validate_on_submit():
        body = (request.form.get("body") or "").strip()
        if not body:
            error = "Write something first."
        elif len(body) > 2000:
            error = "Keep feedback under 2,000 characters."
        else:
            db.session.add(
                Feedback(
                    user_id=current_user.id if current_user.is_authenticated else None,
                    body=body,
                    page=page.split("?", 1)[0] or None,
                )
            )
            db.session.commit()
            track(
                "feedback.sent", user_id=current_user.id if current_user.is_authenticated else None
            )
            db.session.commit()
            sent = True
    return render_template(
        "public/feedback.html",
        sent=sent,
        error=error,
        page=page,
        button_form=ButtonForm(formdata=None),
    ), (400 if error else 200)
