from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user

from app.blueprints.account import bp
from app.blueprints.account.forms import (
    ChangeEmailForm,
    ChangePasswordForm,
    ProfileForm,
)
from app.extensions import db, limiter
from app.forms import ButtonForm
from app.models import Message, TutoringSession, User
from app.models.user import THEMES
from app.services import accounts, connections, messaging, photos, safety, tokens


def _render(status: int = 200, **forms):
    """The settings page, keeping any form that has errors as the user typed it."""
    page = {
        "profile_form": ProfileForm(obj=current_user, formdata=None),
        "email_form": ChangeEmailForm(formdata=None),
        "password_form": ChangePasswordForm(formdata=None),
        "button_form": ButtonForm(formdata=None),
        "blocked": safety.blocked_people(current_user),
    }
    page.update(forms)
    return render_template("account/settings.html", **page), status


@bp.get("")
@login_required
def settings():
    return _render()


@bp.post("/profile")
@login_required
def update_profile():
    form = ProfileForm()
    if not form.validate_on_submit():
        return _render(400, profile_form=form)
    current_user.first_name = form.first_name.data
    current_user.last_name = form.last_name.data
    current_user.timezone = form.timezone.data
    db.session.commit()
    flash("Saved.", "success")
    return redirect(url_for("account.settings"))


@bp.post("/email")
@login_required
@limiter.limit("5 per hour")
def change_email():
    form = ChangeEmailForm()
    if not form.validate_on_submit():
        return _render(400, email_form=form)
    if not current_user.check_password(form.current_password.data):
        form.current_password.errors = ["That password isn't right."]
        return _render(400, email_form=form)
    if form.new_email.data.lower() == current_user.email:
        form.new_email.errors = ["That's already your email address."]
        return _render(400, email_form=form)
    accounts.request_email_change(current_user, form.new_email.data)
    flash(
        f"Check {form.new_email.data} for a link to confirm the change. "
        "Your email stays the same until then.",
        "success",
    )
    return redirect(url_for("account.settings"))


@bp.get("/email/confirm/<token>")
def confirm_email_change(token):
    found = tokens.read_token(tokens.CHANGE_EMAIL, token)
    if found is None:
        flash("That link has expired or was already used.", "error")
        return redirect(url_for("auth.login"))
    user, data = found
    if not accounts.confirm_email_change(user, data["new_email"]):
        flash("That email address is now used by another account.", "error")
        return redirect(url_for("auth.login"))
    flash("Your email is changed. Sign in with the new address.", "success")
    return redirect(url_for("auth.login"))


@bp.post("/password")
@login_required
@limiter.limit("10 per hour")
def change_password():
    form = ChangePasswordForm()
    if not form.validate_on_submit():
        return _render(400, password_form=form)
    if not current_user.check_password(form.current_password.data):
        form.current_password.errors = ["That password isn't right."]
        return _render(400, password_form=form)
    user = current_user._get_current_object()
    accounts.change_password(user, form.new_password.data)
    # Other devices are signed out. This one stays signed in with the new version.
    login_user(user)
    flash("Your password is changed. Other devices were signed out.", "success")
    return redirect(url_for("account.settings"))


@bp.post("/sign-out-everywhere")
@login_required
def sign_out_everywhere():
    if ButtonForm().validate_on_submit():
        user = current_user._get_current_object()
        accounts.sign_out_everywhere(user)
        login_user(user)
        flash("You're signed out on every other device.", "success")
    return redirect(url_for("account.settings"))


@bp.post("/resend-verification")
@login_required
@limiter.limit("5 per hour")
def resend_verification():
    if ButtonForm().validate_on_submit() and not current_user.is_verified:
        accounts.send_verification_email(current_user)
        flash(f"We sent a new link to {current_user.email}.", "success")
    return redirect(url_for("account.settings"))


@bp.post("/appearance")
@login_required
def update_appearance():
    form = ButtonForm()
    theme = request.form.get("theme")
    if form.validate_on_submit() and theme in THEMES:
        current_user.theme_preference = theme
        db.session.commit()
    return redirect(url_for("account.settings"))


@bp.post("/photo")
@login_required
@limiter.limit("20 per hour")
def upload_photo():
    if not ButtonForm().validate_on_submit():
        return redirect(url_for("account.settings"))
    upload = request.files.get("photo")
    if not upload or not upload.filename:
        flash("Choose a photo to upload.", "error")
        return redirect(url_for("account.settings") + "#photo-title")
    try:
        key = photos.save_photo(upload.read())
    except photos.PhotoError as error:
        flash(str(error), "error")
        return redirect(url_for("account.settings") + "#photo-title")
    photos.delete_photo(current_user.photo_key)
    current_user.photo_key = key
    db.session.commit()
    flash("Photo updated.", "success")
    return redirect(url_for("account.settings"))


@bp.post("/photo/remove")
@login_required
def remove_photo():
    if ButtonForm().validate_on_submit() and current_user.photo_key:
        photos.delete_photo(current_user.photo_key)
        current_user.photo_key = None
        db.session.commit()
        flash("Photo removed. Your initials show instead.", "success")
    return redirect(url_for("account.settings"))


# --- Report and block (TRUST_AND_SAFETY.md §8) ---------------------------------


def _report_target(target_type: str, target_id: int):
    """What's being reported and who it's about, if this person may report it."""
    if target_type == "message":
        message = db.session.get(Message, target_id)
        if (
            message is None
            or not message.conversation.has(current_user.id)
            or message.sender_id == current_user.id
        ):
            abort(404)
        return message.sender, f"a message from {message.sender.first_name}"
    if target_type == "session":
        session = db.session.get(TutoringSession, target_id)
        if session is None or not session.is_party(current_user.id):
            abort(404)
        return session.other_party(current_user.id), "a session"
    if target_type == "user":
        person = db.session.get(User, target_id)
        if person is None or person.id == current_user.id:
            abort(404)
        reachable = (
            person.role == "tutor"
            or connections.are_connected(current_user.id, person.id)
            or messaging.find_conversation(current_user.id, person.id)
        )
        if not reachable:
            abort(404)
        return person, person.display_name
    abort(404)


@bp.route(
    "/report/<any(message, session, user):target_type>/<int:target_id>", methods=["GET", "POST"]
)
@login_required
@limiter.limit("10 per hour", methods=["POST"])
def report(target_type, target_id):
    reported, description = _report_target(target_type, target_id)
    if request.method == "POST" and ButtonForm().validate_on_submit():
        category = request.form.get("category")
        if category not in dict(safety.REPORT_CATEGORIES):
            flash("Choose what's wrong.", "error")
        else:
            safety.report(
                current_user._get_current_object(),
                target_type=target_type,
                target_id=target_id,
                reported=reported,
                category=category,
                note=request.form.get("note"),
            )
            return render_template("account/report_sent.html", reported=reported)
    return render_template(
        "account/report.html",
        description=description,
        reported=reported,
        categories=safety.REPORT_CATEGORIES,
        button_form=ButtonForm(formdata=None),
    )


@bp.post("/block/<int:user_id>")
@login_required
def block(user_id):
    from app.models import User

    person = db.session.get(User, user_id)
    if person is None or person.id == current_user.id:
        abort(404)
    if ButtonForm().validate_on_submit():
        safety.block(current_user._get_current_object(), person)
        flash(f"Blocked {person.first_name}. They can't message, request, or book you.", "success")
    return redirect(url_for("account.settings") + "#blocked-title")


@bp.post("/unblock/<int:user_id>")
@login_required
def unblock(user_id):
    if ButtonForm().validate_on_submit():
        safety.unblock(current_user._get_current_object(), user_id)
        flash("Unblocked.", "success")
    return redirect(url_for("account.settings") + "#blocked-title")


# --- Download my data, delete my account (Phase 6a) ------------------------------


@bp.get("/download")
@login_required
@limiter.limit("10 per hour")
def download_data():
    import json

    from flask import Response

    from app.services import data_rights

    body = json.dumps(data_rights.export_data(current_user), indent=2, ensure_ascii=False)
    return Response(
        body,
        mimetype="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="tutivo-my-data.json"',
            "Cache-Control": "no-store",
        },
    )


@bp.route("/delete", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per hour", methods=["POST"])
def delete_account():
    from flask_login import logout_user

    from app.blueprints.account.forms import DeleteAccountForm
    from app.services import data_rights

    blockers = data_rights.deletion_blockers(current_user)
    form = DeleteAccountForm()
    if form.validate_on_submit() and not blockers:
        if not current_user.check_password(form.password.data):
            form.password.errors = ["That password isn't right."]
        else:
            user = current_user._get_current_object()
            data_rights.request_deletion(user)
            when = data_rights.deletion_date(user)
            from flask import session

            # Clear first, so logout_user() can still delete the
            # "Keep me signed in" cookie (see auth.logout).
            session.clear()
            logout_user()
            return render_template("account/deletion_scheduled.html", when=when)
    return render_template(
        "account/delete.html",
        form=form,
        blockers=blockers,
        grace_days=data_rights.GRACE.days,
    ), (400 if form.errors else 200)


@bp.get("/deletion")
@login_required
def deletion_pending():
    from app.services import data_rights

    if current_user.deletion_requested_at is None:
        return redirect(url_for("home.index"))
    return render_template(
        "account/deletion_pending.html",
        when=data_rights.deletion_date(current_user),
        button_form=ButtonForm(formdata=None),
    )


@bp.post("/keep")
@login_required
def keep_account():
    from app.services import data_rights

    if ButtonForm().validate_on_submit() and current_user.deletion_requested_at:
        data_rights.cancel_deletion(current_user._get_current_object())
        flash("Your account is staying. Nothing was deleted.", "success")
    return redirect(url_for("home.index"))
