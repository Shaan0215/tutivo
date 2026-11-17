from datetime import timedelta

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.authz import get_or_404, role_required
from app.blueprints.tutor import bp
from app.blueprints.tutor.forms import (
    BlockForm,
    BookingRulesForm,
    DetailsForm,
    HoursForm,
    NotesForm,
    PaymentForm,
    PaymentMethodsForm,
    PolicyForm,
    SubjectForm,
    SubjectsStepForm,
    WhereForm,
)
from app.extensions import db, limiter
from app.forms import ButtonForm
from app.models import (
    AvailabilityBlock,
    AvailabilityRule,
    Connection,
    Learner,
    TutorSubject,
)
from app.models.availability import WEEKDAYS
from app.models.user import TEEN
from app.services import availability, booking, connections, payments, photos
from app.services import tutors as tutor_service
from app.services.events import track
from app.utils.timeutil import utc_to_local, utcnow

tutor_only = role_required("tutor")


def _profile():
    return tutor_service.get_or_create_profile(current_user._get_current_object())


def _is_teen() -> bool:
    return current_user.age_group() == TEEN


# --- Guided setup -----------------------------------------------------------


@bp.get("/setup")
@tutor_only
def setup():
    profile = _profile()
    step = tutor_service.next_setup_step(profile)
    if step is None:
        tutor_service.finish_setup(profile)
        return redirect(url_for("tutor.profile"))
    return redirect(url_for("tutor.setup_step", step=step))


@bp.route("/setup/<step>", methods=["GET", "POST"])
@tutor_only
def setup_step(step):
    if step not in tutor_service.SETUP_STEPS:
        abort(404)
    profile = _profile()
    number = tutor_service.SETUP_STEPS.index(step) + 1

    if request.method == "POST" and "skip" in request.form:
        if ButtonForm().validate_on_submit():
            tutor_service.mark_step(profile, step)
            db.session.commit()
        return redirect(url_for("tutor.setup"))

    handler = {
        "subjects": _setup_subjects,
        "where": _setup_where,
        "payment": _setup_payment,
        "profile": _setup_profile,
    }[step]
    result = handler(profile)
    if result is True:
        tutor_service.mark_step(profile, step)
        db.session.commit()
        track("tutor.setup_step", user_id=current_user.id, step=step)
        db.session.commit()
        return redirect(url_for("tutor.setup"))
    template, context, status = result
    return (
        render_template(
            template,
            step=step,
            number=number,
            total=len(tutor_service.SETUP_STEPS),
            profile=profile,
            **context,
        ),
        status,
    )


def _setup_subjects(profile):
    form = SubjectsStepForm()
    if request.method == "GET" and profile.subjects:
        form = SubjectsStepForm(
            formdata=None,
            data={
                "subjects": [entry.subject.name for entry in profile.subjects],
                "levels": [entry.level or "" for entry in profile.subjects],
            },
        )
    if request.method == "POST" and form.validate_on_submit():
        if "add_row" in request.form:
            if len(form.subjects) < tutor_service.MAX_SUBJECTS:
                form.subjects.append_entry("")
                form.levels.append_entry("")
            return "tutor/setup_subjects.html", _subjects_context(form), 200
        names = [(n.data or "").strip() for n in form.subjects]
        levels = [(lv.data or "").strip() for lv in form.levels]
        if not any(names):
            form.subjects.entries[0].errors = ["Enter at least one subject, or skip for now."]
            return "tutor/setup_subjects.html", _subjects_context(form), 400
        if any(len(n) > 80 for n in names) or any(len(lv) > 40 for lv in levels):
            form.subjects.entries[0].errors = [
                "Keep subjects under 80 and levels under 40 characters."
            ]
            return "tutor/setup_subjects.html", _subjects_context(form), 400
        # Replace the list with what's on the form.
        profile.subjects.clear()
        db.session.flush()
        for index, name in enumerate(names):
            if name:
                level = levels[index] if index < len(levels) else ""
                tutor_service.add_subject(profile, name, level)
        return True
    status = 400 if form.errors else 200
    return "tutor/setup_subjects.html", _subjects_context(form), status


def _subjects_context(form):
    return {"form": form, "suggestions": tutor_service.subject_suggestions()}


def _setup_where(profile):
    form = WhereForm(obj=profile) if request.method == "GET" else WhereForm()
    if form.validate_on_submit():
        _save_where(profile, form)
        return True
    return (
        "tutor/setup_where.html",
        {"form": form, "is_teen": _is_teen()},
        (400 if form.errors else 200),
    )


def _save_where(profile, form):
    profile.offers_online = form.offers_online.data
    profile.offers_in_person = form.offers_in_person.data
    profile.city = form.city.data or None
    profile.region = form.region.data or None
    profile.zip = form.zip.data or None
    if "default_meeting_link" in request.form:  # not part of the setup step
        profile.default_meeting_link = form.default_meeting_link.data or None


def _setup_payment(profile):
    form = PaymentForm(obj=profile) if request.method == "GET" else PaymentForm()
    if request.method == "GET" and profile.rate_cents:
        form.rate.data = f"{profile.rate_cents / 100:g}"
    if request.method == "GET" and "payment" not in (profile.setup_steps or []):
        # No choice is made for them (TRUST_AND_SAFETY.md §7: nothing pre-checked).
        form.payment_mode.data = None
    if form.validate_on_submit():
        _save_payment(profile, form)
        return True
    return "tutor/setup_payment.html", {"form": form}, (400 if form.errors else 200)


def _save_payment(profile, form):
    profile.payment_mode = form.payment_mode.data
    if form.payment_mode.data == "manual":
        profile.rate_cents = form.rate_cents
        if any(f"price_{m}" in request.form for m in ("30", "45", "60")):
            profile.fixed_prices = form.fixed_prices or None


def _setup_profile(profile):
    form = DetailsForm(obj=profile) if request.method == "GET" else DetailsForm()
    photo_error = None
    if form.validate_on_submit():
        upload = request.files.get("photo")
        if upload and upload.filename:
            try:
                _replace_photo(upload.read())
            except photos.PhotoError as error:
                photo_error = str(error)
        if photo_error is None:
            profile.headline = form.headline.data or None
            tutor_service.mark_step(profile, "profile")
            tutor_service.finish_setup(profile)
            flash("Your profile is ready. Share your link with clients.", "success")
            return True
    status = 400 if (form.errors or photo_error) else 200
    return "tutor/setup_profile.html", {"form": form, "photo_error": photo_error}, status


def _replace_photo(data: bytes) -> None:
    key = photos.save_photo(data)
    photos.delete_photo(current_user.photo_key)
    current_user.photo_key = key
    db.session.commit()


# --- Profile management -------------------------------------------------------


def _render_profile(status=200, **forms):
    profile = _profile()
    page = {
        "profile": profile,
        "subject_form": SubjectForm(formdata=None),
        "details_form": DetailsForm(obj=profile, formdata=None),
        "where_form": WhereForm(obj=profile, formdata=None),
        "payment_form": PaymentForm(obj=profile, formdata=None),
        "policy_form": PolicyForm(obj=profile, formdata=None),
        "button_form": ButtonForm(formdata=None),
        "checklist": tutor_service.checklist(profile),
        "suggestions": tutor_service.subject_suggestions(),
        "is_teen": _is_teen(),
    }
    if profile.rate_cents and "payment_form" not in forms:
        page["payment_form"].rate.data = f"{profile.rate_cents / 100:g}"
    if "payment_form" not in forms:
        for minutes, cents in (profile.fixed_prices or {}).items():
            getattr(page["payment_form"], f"price_{minutes}").data = f"{cents / 100:.2f}"
    if "methods_form" not in forms:
        handles = {m["method"]: m["handle"] for m in (profile.payment_methods or [])}
        page["methods_form"] = PaymentMethodsForm(formdata=None, data=handles)
    page.update(forms)
    return render_template("tutor/profile.html", **page), status


@bp.get("/profile")
@tutor_only
def profile():
    return _render_profile()


@bp.post("/profile/subjects")
@tutor_only
def add_subject():
    form = SubjectForm()
    profile = _profile()
    if not form.validate_on_submit():
        return _render_profile(400, subject_form=form)
    if len(profile.subjects) >= tutor_service.MAX_SUBJECTS:
        form.name.errors = [f"You can list up to {tutor_service.MAX_SUBJECTS} subjects."]
        return _render_profile(400, subject_form=form)
    if tutor_service.add_subject(profile, form.name.data, form.level.data) is None:
        form.name.errors = ["You already list that subject."]
        return _render_profile(400, subject_form=form)
    db.session.commit()
    flash(f"Added {tutor_service.clean_subject_name(form.name.data)}.", "success")
    return redirect(url_for("tutor.profile") + "#subjects-title")


@bp.post("/profile/subjects/<int:entry_id>/remove")
@tutor_only
def remove_subject(entry_id):
    entry = get_or_404(TutorSubject, entry_id, allowed=lambda e: e.tutor_id == current_user.id)
    if ButtonForm().validate_on_submit():
        name = entry.subject.name
        db.session.delete(entry)
        db.session.commit()
        flash(f"Removed {name}.", "success")
    return redirect(url_for("tutor.profile") + "#subjects-title")


@bp.post("/profile/details")
@tutor_only
def update_details():
    form = DetailsForm()
    if not form.validate_on_submit():
        return _render_profile(400, details_form=form)
    profile = _profile()
    profile.headline = form.headline.data or None
    profile.bio = form.bio.data or None
    # Only adults choose; tutors under 18 are never listed (D4).
    profile.listed_in_search = bool(form.listed_in_search.data) and current_user.is_adult()
    db.session.commit()
    flash("Saved.", "success")
    return redirect(url_for("tutor.profile"))


@bp.post("/profile/where")
@tutor_only
def update_where():
    form = WhereForm()
    if not form.validate_on_submit():
        return _render_profile(400, where_form=form)
    _save_where(_profile(), form)
    db.session.commit()
    flash("Saved.", "success")
    return redirect(url_for("tutor.profile"))


@bp.post("/profile/payment")
@tutor_only
def update_payment():
    form = PaymentForm()
    if not form.validate_on_submit():
        return _render_profile(400, payment_form=form)
    profile = _profile()
    _save_payment(profile, form)
    tutor_service.mark_step(profile, "payment")
    db.session.commit()
    flash("Saved.", "success")
    return redirect(url_for("tutor.profile"))


@bp.post("/profile/policy")
@tutor_only
def update_policy():
    form = PolicyForm()
    if not form.validate_on_submit():
        return _render_profile(400, policy_form=form)
    profile = _profile()
    profile.cancellation_policy_text = form.cancellation_policy_text.data or None
    profile.late_cancel_hours = form.late_cancel_hours.data
    db.session.commit()
    flash("Saved.", "success")
    return redirect(url_for("tutor.profile"))


# --- Clients and invites (Phase 4b) ------------------------------------------


def _my_connection(connection) -> bool:
    return connection.tutor_id == current_user.id


@bp.get("/clients")
@tutor_only
def clients():
    rows = connections.connections_for(current_user, "accepted", "pending")
    connected = [c for c in rows if c.status == "accepted"]
    parent_ids = [c.client_id for c in connected if c.client.role == "parent"]
    learners = {}
    if parent_ids:
        for learner in db.session.scalars(
            db.select(Learner).where(Learner.parent_id.in_(parent_ids)).order_by(Learner.first_name)
        ):
            learners.setdefault(learner.parent_id, []).append(learner)
    invite_url = None
    if current_user.is_verified:  # TRUST_AND_SAFETY.md §2: confirmed email before invites
        invite = connections.link_invite(current_user)
        invite_url = url_for("public.invite", token=invite.token, _external=True)
    free = _profile().payment_mode == "free"
    balances = (
        {}
        if free
        else {c.client_id: payments.balance(current_user.id, c.client_id) for c in connected}
    )
    return render_template(
        "tutor/clients.html",
        balances=balances,
        next_times=booking.next_session_times(current_user),
        connected=connected,
        pending=[c for c in rows if c.status == "pending"],
        learners=learners,
        invite_url=invite_url,
        button_form=ButtonForm(formdata=None),
    )


@bp.post("/connections/<int:connection_id>/<any(accept, decline):answer>")
@tutor_only
def answer_request(connection_id, answer):
    connection = get_or_404(Connection, connection_id, allowed=_my_connection)
    if ButtonForm().validate_on_submit():
        try:
            connections.respond(connection, current_user, accept=answer == "accept")
        except connections.ConnectError as error:
            flash(str(error), "error")
        else:
            name = connection.client.first_name
            flash(
                f"You're connected with {name}."
                if answer == "accept"
                else f"Declined {name}'s request.",
                "success",
            )
    if request.form.get("next") == "home":
        return redirect(url_for("home.index"))
    return redirect(url_for("tutor.clients"))


@bp.route("/clients/<int:connection_id>", methods=["GET", "POST"])
@tutor_only
def client_detail(connection_id):
    connection = get_or_404(
        Connection,
        connection_id,
        allowed=lambda c: _my_connection(c) and c.status == "accepted",
    )
    form = NotesForm(obj=connection) if request.method == "GET" else NotesForm()
    if request.method == "POST" and form.validate_on_submit():
        connection.tutor_notes = form.tutor_notes.data or None
        db.session.commit()
        flash("Notes saved.", "success")
        return redirect(url_for("tutor.client_detail", connection_id=connection.id))
    learners = []
    if connection.client.role == "parent":
        learners = list(
            db.session.scalars(
                db.select(Learner)
                .filter_by(parent_id=connection.client_id)
                .order_by(Learner.first_name)
            )
        )
    return (
        render_template(
            "tutor/client_detail.html",
            connection=connection,
            client=connection.client,
            learners=learners,
            form=form,
            button_form=ButtonForm(formdata=None),
        ),
        400 if form.errors else 200,
    )


@bp.post("/clients/<int:connection_id>/end")
@tutor_only
def end_client(connection_id):
    connection = get_or_404(Connection, connection_id, allowed=_my_connection)
    if ButtonForm().validate_on_submit():
        name = connection.client.first_name
        connections.end(connection, current_user)
        flash(f"You're no longer connected with {name}.", "success")
    return redirect(url_for("tutor.clients"))


@bp.post("/invite/new")
@tutor_only
@limiter.limit("10 per day")
def new_invite():
    if ButtonForm().validate_on_submit() and current_user.is_verified:
        connections.new_link_invite(current_user)
        flash("New link made. The old link no longer works.", "success")
    return redirect(url_for("tutor.clients") + "#invite-title")


# --- Open times (Phase 4c) ----------------------------------------------------


def _render_availability(status=200, **forms):
    profile = _profile()
    rules = availability.rules_for(current_user.id)
    by_day = {i: [r for r in rules if r.weekday == i] for i in range(7)}
    today = utc_to_local(utcnow(), current_user.timezone).date()
    preview = availability.open_slots(
        current_user, today, today + timedelta(days=13), duration_minutes=60
    )
    preview_days = {}
    for slot in preview:
        local = utc_to_local(slot.starts_at, current_user.timezone)
        preview_days.setdefault(local.date(), []).append(local)
    page = {
        "by_day": by_day,
        "weekdays": WEEKDAYS,
        "presets": availability.PRESETS,
        "blocks": availability.blocks_for(current_user.id, after=utcnow()),
        "preview_days": list(preview_days.items())[:5],
        "has_rules": bool(rules),
        "hours_form": HoursForm(formdata=None),
        "rules_form": BookingRulesForm(obj=profile, formdata=None),
        "block_form": BlockForm(formdata=None),
        "button_form": ButtonForm(formdata=None),
        "format_minutes": availability.format_minutes,
    }
    page.update(forms)
    return render_template("tutor/availability.html", **page), status


@bp.get("/open-times")
@tutor_only
def open_times():
    return _render_availability()


@bp.post("/open-times/hours")
@tutor_only
def add_hours():
    form = HoursForm()
    if not form.validate_on_submit():
        return _render_availability(400, hours_form=form)
    for day in sorted({int(d) for d in form.days.data}):
        problem = availability.add_rule(current_user.id, day, form.start_minute, form.end_minute)
        if problem:
            db.session.rollback()
            form.start.errors = [problem]
            return _render_availability(400, hours_form=form)
    db.session.commit()
    track("availability.saved", user_id=current_user.id)
    db.session.commit()
    flash("Hours added.", "success")
    return redirect(url_for("tutor.open_times"))


@bp.post("/open-times/preset/<key>")
@tutor_only
def add_preset(key):
    if key not in availability.PRESETS:
        abort(404)
    if ButtonForm().validate_on_submit():
        label, days, start, end = availability.PRESETS[key]
        for day in days:
            availability.add_rule(current_user.id, day, start, end)
        db.session.commit()
        track("availability.saved", user_id=current_user.id)
        db.session.commit()
        flash(f"Added {label[0].lower() + label[1:]}.", "success")
    return redirect(url_for("tutor.open_times"))


@bp.post("/open-times/rules/<int:rule_id>/remove")
@tutor_only
def remove_hours(rule_id):
    rule = get_or_404(AvailabilityRule, rule_id, allowed=lambda r: r.tutor_id == current_user.id)
    if ButtonForm().validate_on_submit():
        db.session.delete(rule)
        db.session.commit()
        flash("Hours removed.", "success")
    return redirect(url_for("tutor.open_times"))


@bp.post("/open-times/rules")
@tutor_only
def update_booking_rules():
    form = BookingRulesForm()
    if not form.validate_on_submit():
        return _render_availability(400, rules_form=form)
    profile = _profile()
    profile.min_notice_hours = form.min_notice_hours.data
    profile.buffer_minutes = form.buffer_minutes.data
    db.session.commit()
    flash("Saved.", "success")
    return redirect(url_for("tutor.open_times"))


@bp.post("/open-times/days-off")
@tutor_only
def add_days_off():
    form = BlockForm()
    if not form.validate_on_submit():
        return _render_availability(400, block_form=form)
    last = form.last_day.data or form.first_day.data
    problem = availability.block_days(
        current_user.id, form.first_day.data, last, current_user.timezone
    )
    if problem:
        form.last_day.errors = [problem]
        return _render_availability(400, block_form=form)
    db.session.commit()
    flash("Days blocked.", "success")
    return redirect(url_for("tutor.open_times") + "#days-off-title")


@bp.post("/open-times/days-off/<int:block_id>/remove")
@tutor_only
def remove_days_off(block_id):
    block = get_or_404(AvailabilityBlock, block_id, allowed=lambda b: b.tutor_id == current_user.id)
    if ButtonForm().validate_on_submit():
        db.session.delete(block)
        db.session.commit()
        flash("Days unblocked.", "success")
    return redirect(url_for("tutor.open_times") + "#days-off-title")


@bp.post("/profile/payment-methods")
@tutor_only
def update_payment_methods():
    form = PaymentMethodsForm()
    if not form.validate_on_submit():
        return _render_profile(400, methods_form=form)
    saved, errors = payments.validate_methods(
        {key: getattr(form, key).data for key in ("venmo", "paypal", "cashapp", "zelle", "other")}
    )
    if errors:
        for key, message in errors.items():
            getattr(form, key).errors = [message]
        return _render_profile(400, methods_form=form)
    _profile().payment_methods = saved or None
    db.session.commit()
    flash("Saved.", "success")
    return redirect(url_for("tutor.profile") + "#methods-title")


# --- Earnings (Phase 4g) ---------------------------------------------------------


@bp.get("/earnings")
@tutor_only
def earnings():
    profile = _profile()
    free = profile.payment_mode == "free"
    return render_template(
        "tutor/earnings.html",
        free=free,
        totals=None if free else payments.earnings(current_user),
        hours=payments.hours(current_user),
        outstanding=[] if free else payments.outstanding_for_tutor(current_user),
        format_hours=payments.format_hours,
        button_form=ButtonForm(formdata=None),
    )
