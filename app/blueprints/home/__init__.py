"""Home screens: the tutor dashboard and the student and parent home. Phase 4e."""

from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.forms import ButtonForm
from app.services import connections
from app.services import home as home_service
from app.services import tutors as tutor_service
from app.utils.timeutil import utcnow

bp = Blueprint("home", __name__)


@bp.get("/home")
@login_required
def index():
    if current_user.role == "tutor":
        profile = tutor_service.get_or_create_profile(current_user._get_current_object())
        if profile.setup_completed_at is None:
            return redirect(url_for("tutor.setup"))
        invite_url = None
        if current_user.is_verified:  # TRUST_AND_SAFETY.md §2
            invite = connections.link_invite(current_user)
            invite_url = url_for("public.invite", token=invite.token, _external=True)
        return render_template(
            "home/tutor.html",
            home=home_service.build(current_user),
            checklist=tutor_service.checklist(profile),
            invite_url=invite_url,
            button_form=ButtonForm(formdata=None),
            now=utcnow(),
        )
    if current_user.role in connections.CLIENT_ROLES:
        return render_template(
            "home/client.html",
            home=home_service.build(current_user),
            tutors=connections.connections_for(current_user, "accepted"),
            button_form=ButtonForm(formdata=None),
            now=utcnow(),
        )
    return redirect(url_for("account.settings"))
