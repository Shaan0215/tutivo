from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user

from app.blueprints.account import bp
from app.blueprints.account.forms import (
    ChangeEmailForm,
    ChangePasswordForm,
    ProfileForm,
)
from app.extensions import db, limiter
from app.forms import ButtonForm
from app.models.user import THEMES
from app.services import accounts, photos, tokens


def _render(status: int = 200, **forms):
    """The settings page, keeping any form that has errors as the user typed it."""
    page = {
        "profile_form": ProfileForm(obj=current_user, formdata=None),
        "email_form": ChangeEmailForm(formdata=None),
        "password_form": ChangePasswordForm(formdata=None),
        "button_form": ButtonForm(formdata=None),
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
