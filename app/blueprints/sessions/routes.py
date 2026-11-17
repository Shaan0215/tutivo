from datetime import UTC, datetime

from flask import Response, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.authz import get_or_404, role_required
from app.blueprints.sessions import bp
from app.blueprints.sessions.forms import (
    CancelForm,
    PlaceForm,
    ReviewForm,
    SummaryForm,
    TopicsForm,
)
from app.extensions import db, limiter
from app.forms import ButtonForm
from app.models import Learner, RescheduleProposal, TutoringSession, User
from app.models.sessions import DURATIONS
from app.services import availability, booking, connections
from app.utils.timeutil import group_by_local_day, utc_to_local, utcnow

clients_only = role_required("student", "parent")
# Sessions shown per "Show earlier" step on the list, and the most at once.
PAGE = 50
MAX_SHOWN = 1000


def _from_timestamp(value) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(value), tz=UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _can_see(session: TutoringSession) -> bool:
    if current_user.id == session.client_id:
        return True
    return current_user.id == session.tutor_id and booking.visible_to_tutor(session)


def _connected_tutor(tutor_id: int) -> User:
    tutor = db.session.get(User, tutor_id)
    if tutor is None or tutor.role != "tutor" or tutor.tutor_profile is None:
        abort(404)
    connection = connections.get_connection(tutor.id, current_user.id)
    if connection is None or connection.status != "accepted":
        abort(404)
    return tutor


def _group_by_day(slots, tz_name):
    days = {}
    for slot in slots:
        local = utc_to_local(slot.starts_at, tz_name)
        days.setdefault(local.date(), []).append((slot, local))
    return list(days.items())


# --- Session list -------------------------------------------------------------


@bp.get("")
@login_required
def index():
    view = "past" if request.args.get("view") == "past" else "upcoming"
    column = TutoringSession.tutor_id if current_user.role == "tutor" else TutoringSession.client_id
    query = db.select(TutoringSession).where(column == current_user.id)
    now = utcnow()
    if view == "upcoming":
        query = query.where(
            TutoringSession.ends_at > now, TutoringSession.status.in_(booking.ACTIVE)
        ).order_by(TutoringSession.starts_at)
    else:
        query = query.where(
            (TutoringSession.ends_at <= now) | TutoringSession.status.notin_(booking.ACTIVE)
        ).order_by(TutoringSession.starts_at.desc())
    if current_user.role == "tutor":
        # Requests held until the client confirms their email stay hidden (in SQL,
        # so the page size is exact).
        query = query.join(User, User.id == TutoringSession.client_id).where(
            (TutoringSession.status != "requested") | User.email_verified_at.isnot(None)
        )
    show = min(max(request.args.get("show", type=int) or PAGE, PAGE), MAX_SHOWN)
    rows = list(db.session.scalars(query.limit(show + 1)))
    more = show + PAGE if len(rows) > show and show < MAX_SHOWN else None
    sessions = rows[:show]
    # Empty states show something real: the tutor's open times, or the client's tutors.
    open_days, tutors, has_open_times = [], [], False
    if not sessions and view == "upcoming":
        if current_user.role == "tutor":
            has_open_times = bool(availability.rules_for(current_user.id))
            open_days = group_by_local_day(
                availability.open_windows(current_user, now=now), current_user.timezone, now
            )
        else:
            tutors = connections.connections_for(current_user, "accepted")
    return render_template(
        "sessions/index.html",
        days=group_by_local_day(sessions, current_user.timezone, now),
        has_sessions=bool(sessions),
        has_open_times=has_open_times,
        open_days=open_days,
        tutors=tutors,
        view=view,
        now=now,
        show_more=more,
    )


# --- Booking --------------------------------------------------------------------


@bp.get("/book/<int:tutor_id>")
@clients_only
def book(tutor_id):
    tutor = _connected_tutor(tutor_id)
    defaults = booking.defaults_for(current_user, tutor)
    minutes = request.args.get("minutes", type=int) or defaults["minutes"]
    if minutes not in DURATIONS:
        minutes = 60
    slots = booking.bookable_slots(tutor, minutes)
    return render_template(
        "sessions/book.html",
        tutor=tutor,
        minutes=minutes,
        durations=DURATIONS,
        days=_group_by_day(slots, current_user.timezone),
        price=booking.quote(tutor, minutes)[0],
    )


@bp.route("/book/<int:tutor_id>/review", methods=["GET", "POST"])
@clients_only
@limiter.limit("30 per day", methods=["POST"])
def review(tutor_id):
    tutor = _connected_tutor(tutor_id)
    defaults = booking.defaults_for(current_user, tutor)
    form = ReviewForm() if request.method == "POST" else ReviewForm(formdata=None)
    form.subject.choices = [(s, s) for s in booking.subject_choices(tutor)]
    form.mode.choices = [
        (m, "Online" if m == "online" else "In person") for m in booking.mode_choices(tutor)
    ]
    learners = []
    if current_user.role == "parent":
        learners = list(
            db.session.scalars(
                db.select(Learner).filter_by(parent_id=current_user.id).order_by(Learner.first_name)
            )
        )
        form.learner_id.choices = [(lr.id, lr.first_name) for lr in learners]

    if request.method == "GET":
        start = _from_timestamp(request.args.get("start"))
        minutes = request.args.get("minutes", type=int)
        if start is None or minutes not in DURATIONS:
            return redirect(url_for("sessions.book", tutor_id=tutor.id))
        form.start.data = int(start.timestamp())
        form.minutes.data = minutes
        form.subject.data = defaults["subject"]
        form.mode.data = (
            defaults["mode"] if defaults["mode"] in booking.mode_choices(tutor) else None
        )
        if learners:
            known = {lr.id for lr in learners}
            form.learner_id.data = (
                defaults["learner_id"] if defaults["learner_id"] in known else learners[0].id
            )
    else:
        start = _from_timestamp(form.start.data)
        minutes = form.minutes.data

    price, _rate = booking.quote(tutor, minutes or 60)
    form.expected_price.data = form.expected_price.data if request.method == "POST" else price
    error = None
    if request.method == "POST" and form.validate_on_submit() and start is not None:
        try:
            session = booking.request_session(
                current_user._get_current_object(),
                tutor,
                start=start,
                minutes=minutes,
                subject=form.subject.data,
                mode=form.mode.data,
                learner_id=form.learner_id.data if learners else None,
                topics=form.topics.data,
                location_note=form.location_note.data,
                expected_price_cents=form.expected_price.data,
            )
        except booking.BookingError as problem:
            error = str(problem)
            form.expected_price.data = price
        else:
            if session.status == "confirmed":
                flash("Session booked. You'll get a confirmation email.", "success")
            elif not current_user.is_verified:
                flash("Confirm your email to send this request to your tutor.", "info")
            else:
                flash(f"Request sent. {tutor.first_name} will confirm it.", "success")
            return redirect(url_for("sessions.detail", session_id=session.id))

    if current_user.role == "parent" and not learners:
        error = error or "Add the learner you're booking for first."
    status = 400 if (form.errors or error) and request.method == "POST" else 200
    return (
        render_template(
            "sessions/review.html",
            tutor=tutor,
            form=form,
            start=start,
            minutes=minutes,
            price=price,
            error=error,
            needs_learner=current_user.role == "parent" and not learners,
        ),
        status,
    )


# --- Session page ---------------------------------------------------------------


@bp.get("/<int:session_id>")
@login_required
def detail(session_id):
    session = get_or_404(TutoringSession, session_id, allowed=_can_see)
    now = utcnow()
    return render_template(
        "sessions/detail.html",
        s=session,
        is_tutor=current_user.id == session.tutor_id,
        other=session.other_party(current_user.id),
        now=now,
        started=session.starts_at <= now,
        live=session.status == "confirmed" and session.starts_at <= now < session.ends_at,
        button_form=ButtonForm(formdata=None),
        cancel_form=CancelForm(formdata=None),
        summary_form=SummaryForm(obj=session, formdata=None),
        topics_form=TopicsForm(formdata=None, data={"topics": session.topics_requested}),
        place_form=PlaceForm(obj=session, formdata=None),
        late_window=session.tutor.tutor_profile.late_cancel_hours,
        pay_options=_pay_options(session),
    )


def _pay_options(session):
    from app.services import payments

    if session.payment is None or current_user.id != session.client_id:
        return []
    return payments.pay_options(session.tutor, session.payment.amount_cents, session.subject)


def _act(session_id, action, *, form_class=ButtonForm, success=None):
    session = get_or_404(TutoringSession, session_id, allowed=_can_see)
    form = form_class()
    if form.validate_on_submit():
        try:
            action(session, form)
        except booking.BookingError as problem:
            flash(str(problem), "error")
        else:
            if success:
                flash(success, "success")
    else:
        for errors in form.errors.values():
            flash(" ".join(errors), "error")
    return _back(session.id)


def _back(session_id: int):
    """Back to home after a one-tap action there, otherwise to the session."""
    if request.form.get("next") == "home":
        return redirect(url_for("home.index"))
    return redirect(url_for("sessions.detail", session_id=session_id))


@bp.post("/<int:session_id>/confirm")
@login_required
def confirm(session_id):
    return _act(
        session_id, lambda s, f: booking.confirm(s, current_user), success="Session confirmed."
    )


@bp.post("/<int:session_id>/decline")
@login_required
def decline(session_id):
    return _act(
        session_id, lambda s, f: booking.decline(s, current_user), success="Request declined."
    )


@bp.post("/<int:session_id>/cancel")
@login_required
def cancel(session_id):
    return _act(
        session_id,
        lambda s, f: booking.cancel(s, current_user, f.reason.data),
        form_class=CancelForm,
        success="Session cancelled.",
    )


@bp.post("/<int:session_id>/complete")
@login_required
def complete(session_id):
    return _act(
        session_id,
        lambda s, f: booking.complete(s, current_user),
        success="Marked completed. Add a summary if you like.",
    )


@bp.post("/<int:session_id>/no-show")
@login_required
def no_show(session_id):
    return _act(
        session_id, lambda s, f: booking.no_show(s, current_user), success="Marked as a no-show."
    )


@bp.post("/<int:session_id>/summary")
@login_required
def summary(session_id):
    return _act(
        session_id,
        lambda s, f: booking.save_summary(s, current_user, f.summary.data or ""),
        form_class=SummaryForm,
        success="Summary saved.",
    )


@bp.post("/<int:session_id>/topics")
@login_required
def topics(session_id):
    return _act(
        session_id,
        lambda s, f: booking.save_topics(s, current_user, f.topics.data or ""),
        form_class=TopicsForm,
        success="Topics saved.",
    )


@bp.post("/<int:session_id>/place")
@login_required
def place(session_id):
    return _act(
        session_id,
        lambda s, f: booking.save_place(s, current_user, f.meeting_link.data, f.location_note.data),
        form_class=PlaceForm,
        success="Saved.",
    )


# --- Rescheduling ---------------------------------------------------------------


@bp.route("/<int:session_id>/reschedule", methods=["GET", "POST"])
@login_required
def reschedule(session_id):
    session = get_or_404(TutoringSession, session_id, allowed=_can_see)
    if request.method == "POST":
        if ButtonForm().validate_on_submit():
            start = _from_timestamp(request.form.get("start"))
            try:
                if start is None:
                    raise booking.BookingError("Pick a time.")
                booking.propose(session, current_user, start)
            except booking.BookingError as problem:
                flash(str(problem), "error")
                return redirect(url_for("sessions.reschedule", session_id=session.id))
            flash(
                f"New time sent. {session.other_party(current_user.id).first_name} will answer.",
                "success",
            )
        return redirect(url_for("sessions.detail", session_id=session.id))
    slots = booking.bookable_slots(session.tutor, session.duration_minutes, exclude_id=session.id)
    return render_template(
        "sessions/reschedule.html",
        s=session,
        days=_group_by_day(slots, current_user.timezone),
        button_form=ButtonForm(formdata=None),
    )


def _proposal(proposal_id) -> RescheduleProposal:
    return get_or_404(RescheduleProposal, proposal_id, allowed=lambda p: _can_see(p.session))


@bp.post("/proposals/<int:proposal_id>/<any(accept, decline, withdraw):answer>")
@login_required
def answer_proposal(proposal_id, answer):
    proposal = _proposal(proposal_id)
    if ButtonForm().validate_on_submit():
        try:
            if answer == "withdraw":
                booking.withdraw_proposal(proposal, current_user)
            else:
                booking.answer_proposal(proposal, current_user, accept=answer == "accept")
        except booking.BookingError as problem:
            flash(str(problem), "error")
        else:
            flash(
                {
                    "accept": "Session moved to the new time.",
                    "decline": "Kept the original time.",
                    "withdraw": "New time withdrawn.",
                }[answer],
                "success",
            )
    return _back(proposal.session_id)


@bp.get("/<int:session_id>/calendar.ics")
@login_required
def calendar(session_id):
    session = get_or_404(TutoringSession, session_id, allowed=_can_see)
    if session.status not in ("confirmed", "requested"):
        abort(404)
    return Response(
        booking.calendar_file(session, current_user),
        mimetype="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="session-{session.id}.ics"'},
    )


@bp.get("/calendar")
@login_required
def calendar_view():
    from app.services import calendar as calendar_service

    view = "month" if request.args.get("view") == "month" else "week"
    today = utc_to_local(utcnow(), current_user.timezone).date()
    try:
        anchor = datetime.strptime(request.args.get("date", ""), "%Y-%m-%d").date()
    except ValueError:
        anchor = today
    data = (
        calendar_service.month(current_user, anchor)
        if view == "month"
        else calendar_service.week(current_user, anchor)
    )
    return render_template(f"sessions/calendar_{view}.html", view=view, cal=data, now=utcnow())


# --- Payments (Phase 4g) --------------------------------------------------------


@bp.post("/payments/<int:payment_id>/<any(reported, received, unpaid, waive, remind):action>")
@login_required
@limiter.limit("60 per hour")
def payment_action(payment_id, action):
    from app.models import Payment
    from app.services import payments

    payment = get_or_404(
        Payment, payment_id, allowed=lambda p: current_user.id in (p.tutor_id, p.payer_id)
    )
    if ButtonForm().validate_on_submit():
        steps = {
            "reported": (payments.report_paid, "Thanks. Your tutor will confirm it."),
            "received": (payments.confirm_received, "Marked as received."),
            "unpaid": (payments.mark_unpaid, "Marked as not received."),
            "waive": (payments.waive, "Payment waived."),
            "remind": (payments.send_reminder, "Reminder sent."),
        }
        function, message = steps[action]
        try:
            function(payment, current_user._get_current_object())
        except payments.PaymentError as problem:
            flash(str(problem), "error")
        else:
            flash(message, "success")
    destination = request.form.get("next")
    if destination == "home":
        return redirect(url_for("home.index"))
    if destination == "earnings":
        return redirect(url_for("tutor.earnings"))
    if destination == "payments":
        return redirect(url_for("client.payments"))
    return redirect(url_for("sessions.detail", session_id=payment.session_id))
