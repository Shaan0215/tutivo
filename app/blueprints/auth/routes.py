from datetime import date

from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms.validators import ValidationError

from app.blueprints.auth import bp
from app.blueprints.auth.forms import (
    ForgotPasswordForm,
    LoginForm,
    ResetPasswordForm,
    SignupDetailsForm,
    SignupStartForm,
    validate_birth,
)
from app.extensions import db, limiter
from app.forms import ButtonForm
from app.models.user import ADULT, UNDER_13, age_group_for
from app.security import is_safe_next_url
from app.services import accounts, connections, tokens
from app.services.events import track
from app.utils.timeutil import is_valid_timezone

AGE_BLOCK_KEY = "signup_age_blocked"
INVITE_KEY = "invite_token"
SIGNUP_KEY = "signup"
# Checked against a missing account so a wrong email takes as long as a wrong password.
_DUMMY_HASH = generate_password_hash("not a real password")


def home_url() -> str:
    """Where people land after signing in: their home screen (Phase 4e)."""
    if current_user.is_authenticated and current_user.role in ("tutor", "student", "parent"):
        return url_for("home.index")
    if current_user.is_authenticated and current_user.role == "admin":
        return url_for("admin.index")
    return url_for("account.settings")


def start_session(user, remember: bool = False) -> None:
    """Sign in with a fresh session (a new session ID, TRUST_AND_SAFETY.md §2).

    An invite link opened before signing in is kept and used to connect.
    """
    invite_token = session.get(INVITE_KEY)
    session.clear()
    login_user(user, remember=remember)
    if invite_token:
        _use_invite(invite_token, user)


def _use_invite(token: str, user) -> None:
    invite = connections.find_invite(token)
    if invite is None or user.role not in connections.CLIENT_ROLES:
        return
    try:
        connections.connect_via_invite(invite, user)
    except connections.ConnectError:
        return
    flash(f"You're connected with {invite.tutor.first_name}.", "success")


def _invite_tutor():
    token = session.get(INVITE_KEY)
    invite = connections.find_invite(token) if token else None
    return invite.tutor if invite else None


def _login_email_key() -> str:
    return "login:" + (request.form.get("email") or "").strip().lower()


def _forgot_email_key() -> str:
    return "forgot:" + (request.form.get("email") or "").strip().lower()


def _failed_login(response) -> bool:
    return response.status_code != 302


@bp.before_request
def signed_in_users_skip_auth_pages():
    if current_user.is_authenticated and request.endpoint in (
        "auth.signup",
        "auth.signup_details",
        "auth.login",
        "auth.forgot_password",
    ):
        return redirect(home_url())


@bp.route("/signup", methods=["GET", "POST"])
@limiter.limit("60 per hour", methods=["POST"])
def signup():
    if session.get(AGE_BLOCK_KEY):
        return render_template("auth/too_young.html"), 403

    form = SignupStartForm()
    invited_by = _invite_tutor()
    if invited_by:
        form.role.choices = [c for c in form.role.choices if c[0] != "tutor"]
    if form.validate_on_submit():
        try:
            month, year = validate_birth(form)
        except ValidationError as error:
            form.birth_year.errors = [str(error)]
            return render_template("auth/signup_start.html", form=form, invited_by=invited_by), 400
        group = age_group_for(month, year, _today())
        if group == UNDER_13:
            # Nothing they entered is kept. Only this browser session is blocked.
            session.pop(SIGNUP_KEY, None)
            session[AGE_BLOCK_KEY] = True
            return render_template("auth/too_young.html"), 403
        if form.role.data == "parent" and group != ADULT:
            form.role.errors = ["Parent accounts are for people 18 and older."]
            return render_template("auth/signup_start.html", form=form, invited_by=invited_by), 400
        session[SIGNUP_KEY] = {"role": form.role.data, "month": month, "year": year}
        return redirect(url_for("auth.signup_details"))
    status = 400 if form.errors else 200
    return render_template("auth/signup_start.html", form=form, invited_by=invited_by), status


@bp.route("/signup/details", methods=["GET", "POST"])
@limiter.limit("60 per hour", methods=["POST"])
def signup_details():
    if session.get(AGE_BLOCK_KEY):
        return render_template("auth/too_young.html"), 403
    started = session.get(SIGNUP_KEY)
    if not started:
        return redirect(url_for("auth.signup"))

    form = SignupDetailsForm()
    if form.validate_on_submit():
        timezone = form.timezone.data
        if not is_valid_timezone(timezone or ""):
            timezone = _default_timezone()
        user = accounts.sign_up(
            role=started["role"],
            email=form.email.data,
            password=form.password.data,
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            birth_month=started["month"],
            birth_year=started["year"],
            timezone=timezone,
        )
        session.pop(SIGNUP_KEY, None)
        session["check_email"] = form.email.data.lower()
        invite = connections.find_invite(session.get(INVITE_KEY) or "")
        if user is not None and invite is not None:
            # Signing up through an invite connects right away (PLAN.md §3).
            connections.connect_via_invite(invite, user)
            session.pop(INVITE_KEY, None)
            session["connected_with"] = invite.tutor.first_name
        return redirect(url_for("auth.check_email"))
    status = 400 if form.errors else 200
    return render_template("auth/signup_details.html", form=form, role=started["role"]), status


@bp.get("/check-email")
def check_email():
    return render_template(
        "auth/check_email.html",
        email=session.get("check_email"),
        connected_with=session.get("connected_with"),
    )


@bp.get("/verify/<token>")
def verify_email(token):
    found = tokens.read_token(tokens.VERIFY_EMAIL, token)
    if found is None:
        flash("That link has expired or was already used. Sign in to get a new one.", "error")
        return redirect(url_for("auth.login"))
    user, _ = found
    first_time = user.email_verified_at is None
    accounts.mark_verified(user)
    if first_time and not current_user.is_authenticated:
        # Opening the link proves the inbox is theirs. It signs in only once.
        start_session(user)
    flash("Your email is confirmed.", "success")
    return redirect(home_url() if current_user.is_authenticated else url_for("auth.login"))


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("100 per 15 minutes", methods=["POST"])
@limiter.limit(
    "5 per 15 minutes", key_func=_login_email_key, methods=["POST"], deduct_when=_failed_login
)
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = accounts.find_by_email(form.email.data)
        password_ok = (
            user.check_password(form.password.data)
            if user
            else _check_dummy_password(form.password.data)
        )
        if user and password_ok and user.is_active:
            start_session(user, remember=form.remember.data)
            track("login.succeeded", user_id=user.id)
            db.session.commit()
            target = request.args.get("next")
            return redirect(target if is_safe_next_url(target) else home_url())
        form.password.errors = ["Email or password is incorrect."]
        form.password.data = ""
        return render_template("auth/login.html", form=form), 200
    return render_template("auth/login.html", form=form)


@bp.post("/logout")
def logout():
    form = ButtonForm()
    if form.validate_on_submit():
        # Clear first: logout_user() then leaves a note in the session asking
        # for the "Keep me signed in" cookie to be deleted. Clearing after it
        # would erase that note and keep the person signed in.
        session.clear()
        logout_user()
        flash("You're signed out.", "success")
    return redirect(url_for("public.index"))


@bp.route("/forgot", methods=["GET", "POST"])
@limiter.limit("30 per hour", methods=["POST"])
@limiter.limit("3 per hour", key_func=_forgot_email_key, methods=["POST"])
def forgot_password():
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        accounts.send_password_reset(form.email.data)
        return render_template("auth/forgot_sent.html", email=form.email.data)
    return render_template("auth/forgot.html", form=form)


@bp.route("/reset/<token>", methods=["GET", "POST"])
@limiter.limit("30 per hour", methods=["POST"])
def reset_password(token):
    found = tokens.read_token(tokens.RESET_PASSWORD, token)
    if found is None:
        flash("That reset link has expired or was already used. Ask for a new one.", "error")
        return redirect(url_for("auth.forgot_password"))
    user, _ = found
    form = ResetPasswordForm()
    if form.validate_on_submit():
        accounts.change_password(user, form.password.data)
        # Following the emailed link proves the inbox is theirs, so it counts as verified.
        accounts.mark_verified(user)
        if current_user.is_authenticated:
            logout_user()
        flash("Your password is changed. Sign in with the new one.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/reset.html", form=form)


def _check_dummy_password(password: str) -> bool:
    check_password_hash(_DUMMY_HASH, password)
    return False


def _default_timezone() -> str:
    return current_app.config["DEFAULT_TIMEZONE"]


def _today() -> date:
    return date.today()
