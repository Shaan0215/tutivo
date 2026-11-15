"""The operator's admin area. Admin accounts come only from `flask create-admin`."""

from flask import Response, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.authz import get_or_404, role_required
from app.blueprints.admin import bp
from app.extensions import db
from app.forms import ButtonForm
from app.models import AuditLog, Feedback, Report, User
from app.services import metrics, moderation, safety
from app.services.data_rights import GRACE

admin_only = role_required("admin")


@bp.get("")
@admin_only
def index():
    return render_template(
        "admin/index.html",
        open_reports=len(moderation.queue("open")),
        numbers=metrics.compute(),
    )


@bp.get("/reports")
@admin_only
def reports():
    status = request.args.get("status", "open")
    if status not in ("open", "dismissed", "actioned"):
        status = "open"
    return render_template(
        "admin/reports.html",
        reports=moderation.queue(status),
        current_status=status,
        can_open=lambda r: moderation.can_open(r, current_user),
        categories=dict(safety.REPORT_CATEGORIES),
    )


@bp.get("/reports/<int:report_id>")
@admin_only
def report(report_id):
    entry = get_or_404(Report, report_id, allowed=lambda r: moderation.can_open(r, current_user))
    return render_template(
        "admin/report.html",
        report=entry,
        context=moderation.context_for(entry, current_user),
        category=dict(safety.REPORT_CATEGORIES).get(entry.category, entry.category),
        button_form=ButtonForm(formdata=None),
    )


@bp.post("/reports/<int:report_id>/<any(dismiss, warn, deactivate, remove_message, reopen):action>")
@admin_only
def report_action(report_id, action):
    entry = get_or_404(Report, report_id, allowed=lambda r: moderation.can_open(r, current_user))
    if ButtonForm().validate_on_submit():
        try:
            moderation.act(entry, current_user, action, request.form.get("note"))
        except moderation.ModerationError as problem:
            flash(str(problem), "error")
            return redirect(url_for("admin.report", report_id=entry.id))
        flash("Done.", "success")
    return redirect(url_for("admin.reports"))


@bp.get("/users")
@admin_only
def users():
    query = request.args.get("q", "")
    return render_template(
        "admin/users.html", query=query, users=moderation.find_users(query), searched=bool(query)
    )


@bp.get("/users/<int:user_id>")
@admin_only
def user(user_id):
    person = db.session.get(User, user_id)
    if person is None:
        abort(404)
    reports_about = db.session.scalars(
        db.select(Report).filter_by(reported_user_id=person.id).order_by(Report.created_at.desc())
    ).all()
    return render_template(
        "admin/user.html",
        person=person,
        reports_about=reports_about,
        button_form=ButtonForm(formdata=None),
    )


@bp.post("/users/<int:user_id>/<any(deactivate, reactivate):action>")
@admin_only
def user_action(user_id, action):
    person = db.session.get(User, user_id)
    if person is None:
        abort(404)
    if ButtonForm().validate_on_submit():
        try:
            moderation.set_active(person, current_user, active=action == "reactivate")
        except moderation.ModerationError as problem:
            flash(str(problem), "error")
        else:
            flash(
                "Account reactivated." if action == "reactivate" else "Account deactivated.",
                "success",
            )
    return redirect(url_for("admin.user", user_id=person.id))


@bp.get("/deletions")
@admin_only
def deletions():
    waiting = db.session.scalars(
        db.select(User)
        .where(User.deletion_requested_at.isnot(None), User.email.notlike("%@deleted.invalid"))
        .order_by(User.deletion_requested_at)
    ).all()
    log = db.session.scalars(
        db.select(AuditLog)
        .filter_by(action="account.deleted")
        .order_by(AuditLog.created_at.desc())
        .limit(200)
    ).all()
    return render_template("admin/deletions.html", waiting=waiting, log=log, grace=GRACE)


@bp.get("/feedback")
@admin_only
def feedback():
    entries = db.session.scalars(
        db.select(Feedback).order_by(Feedback.created_at.desc()).limit(200)
    ).all()
    return render_template("admin/feedback.html", entries=entries)


@bp.get("/metrics")
@admin_only
def metrics_page():
    from app.models import MetricSnapshot

    snapshots = db.session.scalars(
        db.select(MetricSnapshot).order_by(MetricSnapshot.week_start.desc()).limit(12)
    ).all()
    return render_template("admin/metrics.html", numbers=metrics.compute(), snapshots=snapshots)


@bp.get("/metrics.csv")
@admin_only
def metrics_csv():
    return Response(
        metrics.snapshots_csv(),
        mimetype="text/csv",
        headers={"Content-Disposition": 'attachment; filename="tutivo-weekly-metrics.csv"'},
    )
