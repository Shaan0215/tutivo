"""Screens for students and parents: their tutors, finding tutors, learners."""

from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.authz import get_or_404, role_required
from app.blueprints.client import bp
from app.blueprints.client.forms import LearnerForm
from app.extensions import db, limiter
from app.forms import ButtonForm
from app.models import Connection, Learner, User
from app.models.user import TEEN
from app.services import booking, connections
from app.services.search import search_tutors

clients_only = role_required("student", "parent")
parents_only = role_required("parent")


def _mine(connection: Connection) -> bool:
    return connection.client_id == current_user.id


# --- My tutors ----------------------------------------------------------------


@bp.get("/tutors")
@clients_only
def tutors():
    rows = connections.connections_for(current_user, "accepted", "pending", "declined")
    return render_template(
        "client/tutors.html",
        connected=[c for c in rows if c.status == "accepted"],
        next_times=booking.next_session_times(current_user),
        pending=[c for c in rows if c.status == "pending"],
        declined=[c for c in rows if c.status == "declined"],
        button_form=ButtonForm(formdata=None),
    )


@bp.post("/connections/<int:connection_id>/end")
@clients_only
def end_connection(connection_id):
    connection = get_or_404(Connection, connection_id, allowed=_mine)
    if ButtonForm().validate_on_submit():
        name = connection.tutor.first_name
        was_pending = connection.status == "pending"
        connections.end(connection, current_user)
        flash(
            f"Request to {name} withdrawn."
            if was_pending
            else f"You're no longer connected with {name}.",
            "success",
        )
    return redirect(url_for("client.tutors"))


# --- Find a tutor -------------------------------------------------------------


def _teen_search_blocked() -> bool:
    return current_user.age_group() == TEEN and not current_app.config["TEEN_SEARCH_ENABLED"]


@bp.get("/find")
@clients_only
def find():
    subject = request.args.get("subject", "")
    city = request.args.get("city", "")
    zip_code = request.args.get("zip", "")
    searched = any([subject.strip(), city.strip(), zip_code.strip()])
    results = []
    if searched and not _teen_search_blocked():
        from app.services.safety import is_blocked

        results = [
            p
            for p in search_tutors(subject, city, zip_code)
            if not is_blocked(current_user.id, p.user_id)
        ]
    return render_template(
        "client/find.html",
        subject=subject,
        city=city,
        zip_code=zip_code,
        searched=searched,
        results=results,
        blocked=_teen_search_blocked(),
    )


@bp.route("/request/<int:tutor_id>", methods=["GET", "POST"])
@clients_only
@limiter.limit("20 per day", methods=["POST"])
def request_tutor(tutor_id):
    tutor = db.session.get(User, tutor_id)
    if tutor is None or tutor.role != "tutor" or tutor.tutor_profile is None:
        abort(404)
    reason = connections.can_request(current_user, tutor)
    if request.method == "POST" and ButtonForm().validate_on_submit():
        try:
            connections.request_connection(current_user._get_current_object(), tutor)
        except connections.ConnectError as error:
            flash(str(error), "error")
            return redirect(url_for("public.tutor_profile", slug=tutor.tutor_profile.slug))
        flash(f"Request sent. {tutor.first_name} will see it on their Clients page.", "success")
        return redirect(url_for("client.tutors"))
    return render_template(
        "client/request.html",
        tutor=tutor,
        reason=reason,
        show_safety_tips=current_user.age_group() == TEEN,
        button_form=ButtonForm(formdata=None),
    )


# --- Learners (parents) ------------------------------------------------------


def _my_learner(learner: Learner) -> bool:
    return learner.parent_id == current_user.id


def _learners():
    return list(
        db.session.scalars(
            db.select(Learner).filter_by(parent_id=current_user.id).order_by(Learner.first_name)
        )
    )


@bp.get("/learners")
@parents_only
def learners():
    return render_template(
        "client/learners.html",
        learners=_learners(),
        form=LearnerForm(formdata=None),
        button_form=ButtonForm(formdata=None),
    )


@bp.post("/learners")
@parents_only
def add_learner():
    form = LearnerForm()
    if not form.validate_on_submit():
        return (
            render_template(
                "client/learners.html",
                learners=_learners(),
                form=form,
                button_form=ButtonForm(formdata=None),
            ),
            400,
        )
    if len(_learners()) >= 10:
        flash("You can add up to 10 learners.", "error")
        return redirect(url_for("client.learners"))
    db.session.add(
        Learner(
            parent_id=current_user.id,
            first_name=form.first_name.data,
            grade_level=form.grade_level.data,
            notes=form.notes.data or None,
        )
    )
    db.session.commit()
    flash(f"Added {form.first_name.data}.", "success")
    return redirect(url_for("client.learners"))


@bp.route("/learners/<int:learner_id>", methods=["GET", "POST"])
@parents_only
def edit_learner(learner_id):
    learner = get_or_404(Learner, learner_id, allowed=_my_learner)
    form = LearnerForm(obj=learner) if request.method == "GET" else LearnerForm()
    if request.method == "POST" and form.validate_on_submit():
        learner.first_name = form.first_name.data
        learner.grade_level = form.grade_level.data
        learner.notes = form.notes.data or None
        db.session.commit()
        flash("Saved.", "success")
        return redirect(url_for("client.learners"))
    status = 400 if form.errors else 200
    return (
        render_template(
            "client/learner_edit.html",
            learner=learner,
            form=form,
            button_form=ButtonForm(formdata=None),
        ),
        status,
    )


@bp.post("/learners/<int:learner_id>/remove")
@parents_only
def remove_learner(learner_id):
    learner = get_or_404(Learner, learner_id, allowed=_my_learner)
    if ButtonForm().validate_on_submit():
        name = learner.first_name
        db.session.delete(learner)
        db.session.commit()
        flash(f"Removed {name}.", "success")
    return redirect(url_for("client.learners"))


@bp.get("/payments")
@clients_only
def payments():
    from app.services import payments as payment_service

    due = payment_service.outstanding_for_payer(current_user)
    return render_template(
        "client/payments.html",
        due=due,
        pay_options=payment_service.pay_options,
        button_form=ButtonForm(formdata=None),
    )
