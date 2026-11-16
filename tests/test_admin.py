"""Phase 6b: admin area, reports queue, escalation, users, deletions, metrics."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, Feedback, MetricSnapshot
from app.services import data_rights, messaging, metrics, safety
from app.services.email import outbox
from app.utils.timeutil import utcnow
from tests.test_auth import make_user, sign_in
from tests.test_booking import book, make_past_session
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)


@pytest.fixture
def operator(app, db):
    app.config["OPERATOR_EMAIL"] = "operator@example.com"
    return make_user(db, email="operator@example.com", role="admin")


@pytest.fixture
def operator_browser(app, operator):
    browser = app.test_client()
    sign_in(browser, email="operator@example.com")
    return browser


@pytest.fixture
def helper_browser(app, db):
    """A second admin who isn't the operator (for example the owner)."""
    make_user(db, email="owner@example.com", role="admin")
    browser = app.test_client()
    sign_in(browser, email="owner@example.com")
    return browser


def report_message(tutor, student, category="spam"):  # noqa: F811
    message = messaging.send(student, tutor, "Reported text")
    return safety.report(
        tutor,
        target_type="message",
        target_id=message.id,
        reported=student,
        category=category,
        note="Please look",
    ), message


# --- Access ---------------------------------------------------------------------------


def test_admin_area_is_admins_only(app, db, student, operator_browser):  # noqa: F811
    assert operator_browser.get("/admin").status_code == 200
    browser = app.test_client()
    sign_in(browser, email="sam@example.com")
    for path in ["/admin", "/admin/reports", "/admin/users", "/admin/metrics", "/admin/feedback"]:
        assert browser.get(path).status_code == 404


def test_admin_lands_on_admin(app, operator):
    browser = app.test_client()
    assert sign_in(browser, email="operator@example.com").location.endswith("/admin")


# --- Reports queue ---------------------------------------------------------------------


def test_queue_and_viewing_a_report_is_logged(db, tutor, student, operator_browser):  # noqa: F811
    report, _ = report_message(tutor, student)
    queue = operator_browser.get("/admin/reports").get_data(as_text=True)
    assert f"#{report.id}" in queue
    page = operator_browser.get(f"/admin/reports/{report.id}").get_data(as_text=True)
    assert "Reported text" in page and "Please look" in page
    entry = db.session.scalar(select(AuditLog).filter_by(action="admin.viewed_reported_messages"))
    assert entry.target_id == report.id


def test_urgent_reports_are_operator_only(db, tutor, student, operator, helper_browser):  # noqa: F811
    urgent, _ = report_message(tutor, student, category="threats")
    assert urgent.escalated
    queue = helper_browser.get("/admin/reports").get_data(as_text=True)
    assert "Sent to the operator" in queue
    assert helper_browser.get(f"/admin/reports/{urgent.id}").status_code == 404
    assert helper_browser.post(f"/admin/reports/{urgent.id}/dismiss").status_code == 404
    ordinary, _ = report_message(tutor, student, category="spam")
    assert helper_browser.get(f"/admin/reports/{ordinary.id}").status_code == 200


def test_dismiss_and_reopen(db, tutor, student, operator_browser):  # noqa: F811
    report, _ = report_message(tutor, student)
    operator_browser.post(f"/admin/reports/{report.id}/dismiss")
    db.session.refresh(report)
    assert report.status == "dismissed"
    operator_browser.post(f"/admin/reports/{report.id}/reopen")
    db.session.refresh(report)
    assert report.status == "open"


def test_warn_emails_the_reported_person(db, tutor, student, operator_browser):  # noqa: F811
    report, _ = report_message(tutor, student)
    outbox().clear()
    operator_browser.post(f"/admin/reports/{report.id}/warn", data={"note": "Be kind."})
    assert outbox()[-1].to == "sam@example.com" and "Be kind." in outbox()[-1].text
    db.session.refresh(report)
    assert report.status == "actioned"


def test_remove_message(db, tutor, student, operator_browser):  # noqa: F811
    report, message = report_message(tutor, student)
    operator_browser.post(f"/admin/reports/{report.id}/remove_message")
    db.session.refresh(message)
    assert message.body == ""


def test_deactivate_from_a_report_signs_them_out(app, db, tutor, student, operator_browser):  # noqa: F811
    report, _ = report_message(tutor, student)
    student_browser = app.test_client()
    sign_in(student_browser, email="sam@example.com")
    operator_browser.post(f"/admin/reports/{report.id}/deactivate")
    db.session.refresh(student)
    assert student.deactivated_at is not None
    assert student_browser.get("/home").status_code == 302
    actions = {e.action for e in db.session.scalars(select(AuditLog))}
    assert "report.deactivate" in actions


# --- Users ---------------------------------------------------------------------------


def test_user_lookup_and_reactivate(db, student, operator_browser):  # noqa: F811
    page = operator_browser.get("/admin/users?q=sam@").get_data(as_text=True)
    assert "sam@example.com" in page
    assert "sam@example.com" not in operator_browser.get("/admin/users?q=sa").get_data(
        as_text=True
    )  # too short to search
    operator_browser.post(f"/admin/users/{student.id}/deactivate")
    db.session.refresh(student)
    assert student.deactivated_at is not None
    operator_browser.post(f"/admin/users/{student.id}/reactivate")
    db.session.refresh(student)
    assert student.deactivated_at is None
    logged = {e.action for e in db.session.scalars(select(AuditLog))}
    assert {"user.deactivated", "user.reactivated"} <= logged


def test_user_page_shows_no_password_or_messages(db, tutor, student, operator_browser):  # noqa: F811
    messaging.send(student, tutor, "Private words")
    page = operator_browser.get(f"/admin/users/{student.id}").get_data(as_text=True)
    assert "Private words" not in page and student.password_hash not in page


def test_admins_cannot_deactivate_admins(db, operator, operator_browser):
    other = make_user(db, email="admin2@example.com", role="admin")
    operator_browser.post(f"/admin/users/{other.id}/deactivate")
    db.session.refresh(other)
    assert other.deactivated_at is None


# --- Deletions and feedback ----------------------------------------------------------------


def test_deletions_page(db, student, operator_browser):  # noqa: F811
    data_rights.request_deletion(student)
    assert f"Account #{student.id}" in operator_browser.get("/admin/deletions").get_data(
        as_text=True
    )
    data_rights.process_deletions(now=utcnow() + timedelta(days=15))
    page = operator_browser.get("/admin/deletions").get_data(as_text=True)
    assert "deleted" in page and "sam@example.com" not in page


def test_feedback_shows_in_admin(db, operator_browser):
    db.session.add(Feedback(body="Love the calendar", page="/sessions"))
    db.session.commit()
    assert "Love the calendar" in operator_browser.get("/admin/feedback").get_data(as_text=True)


# --- Metrics ----------------------------------------------------------------------------------


def test_metrics_numbers(db, tutor, student):  # noqa: F811
    from app.services import booking

    book(student, tutor)
    past = make_past_session(db, tutor, student)
    booking.complete(past, tutor)
    numbers = metrics.compute()
    assert (numbers["tutors"], numbers["students"]) == (1, 1)
    assert numbers["sessions_booked"] == 2 and numbers["sessions_completed"] == 1
    assert numbers["hours_completed"] == 1.0
    assert numbers["active_connections"] == 1
    assert numbers["weekly_active_users"] >= 2


def test_funnel_counts(app, client, db):
    from tests.test_auth import sign_up

    sign_up(client, email="new@example.com")
    signup = metrics.compute()["funnels"][0]
    assert (signup["started"], signup["finished"]) == (1, 0)


def test_weekly_snapshot_is_one_row_per_week(db, tutor):  # noqa: F811
    # A fixed Wednesday noon. With the real clock, this failed on Sunday nights
    # (UTC), when "15 minutes later" was already next week.
    now = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)
    metrics.save_weekly_snapshot(now)
    metrics.save_weekly_snapshot(now + timedelta(minutes=15))
    assert len(db.session.scalars(select(MetricSnapshot)).all()) == 1
    metrics.save_weekly_snapshot(now + timedelta(days=7))
    assert len(db.session.scalars(select(MetricSnapshot)).all()) == 2


def test_metrics_page_and_csv(db, tutor, operator_browser):  # noqa: F811
    metrics.save_weekly_snapshot()
    assert "Where people stop" in operator_browser.get("/admin/metrics").get_data(as_text=True)
    response = operator_browser.get("/admin/metrics.csv")
    assert response.mimetype == "text/csv"
    lines = response.get_data(as_text=True).strip().splitlines()
    assert lines[0].startswith("week_start,tutors") and len(lines) == 2


def test_jobs_save_the_snapshot(app, db):
    result = app.test_cli_runner().invoke(args=["run-jobs"])
    assert "weekly_metrics: ok" in result.output
    assert db.session.scalar(select(MetricSnapshot)) is not None
