"""Phase 6a: download my data, delete my account, feedback, and the cookie notice."""

import io
import json
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, Feedback, Learner, Message, Payment, TutorProfile, User
from app.services import booking, connections, data_rights, messaging, photos
from app.services.email import outbox
from app.utils.timeutil import utcnow
from tests.test_auth import PASSWORD, make_user, sign_in
from tests.test_booking import book, make_past_session
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)
from tests.test_tutor import image_bytes

# --- Download my data -----------------------------------------------------------------


def test_download_contains_my_data_and_no_password(app, db, tutor, student):  # noqa: F811
    connection = connections.get_connection(tutor.id, student.id)
    connection.tutor_notes = "Needs verb drills"
    db.session.commit()
    book(student, tutor)
    messaging.send(student, tutor, "Hello there")
    browser = app.test_client()
    sign_in(browser, email="tutor@example.com")
    response = browser.get("/account/download")
    assert response.headers["Content-Disposition"].startswith("attachment")
    data = json.loads(response.data)
    assert data["account"]["email"] == "tutor@example.com"
    assert data["tutor_profile"]["subjects"][0]["subject"] == "Latin"
    assert data["connections"][0]["your_private_notes"] == "Needs verb drills"
    assert data["sessions"][0]["subject"] == "Latin"
    assert data["messages"][0]["messages"][0]["body"] == "Hello there"
    assert "password" not in response.get_data(as_text=True).lower()


def test_client_download_never_includes_the_tutors_private_notes(app, db, tutor, student):  # noqa: F811
    connections.get_connection(tutor.id, student.id).tutor_notes = "Secret note"
    db.session.commit()
    data = data_rights.export_data(student)
    assert "Secret note" not in json.dumps(data)


# --- Requesting deletion -------------------------------------------------------------


@pytest.fixture
def signed_in_student(app, db, student):  # noqa: F811
    browser = app.test_client()
    sign_in(browser, email="sam@example.com")
    return browser


def test_delete_needs_the_password(db, student, signed_in_student):  # noqa: F811
    response = signed_in_student.post("/account/delete", data={"password": "wrong"})
    assert response.status_code == 400
    db.session.refresh(student)
    assert student.deletion_requested_at is None


def test_delete_schedules_signs_out_and_emails(db, student, signed_in_student):  # noqa: F811
    outbox().clear()
    response = signed_in_student.post("/account/delete", data={"password": PASSWORD})
    assert b"will be deleted" in response.data
    db.session.refresh(student)
    assert student.deletion_requested_at is not None
    assert signed_in_student.get("/home").status_code == 302  # signed out everywhere
    assert "scheduled for deletion" in outbox()[-1].text


def test_delete_also_forgets_keep_me_signed_in(app, db, student):  # noqa: F811
    browser = app.test_client()
    sign_in(browser, email="sam@example.com", remember="y")
    assert browser.get_cookie("remember_token") is not None
    browser.post("/account/delete", data={"password": PASSWORD})
    assert browser.get_cookie("remember_token") is None


def test_signing_in_during_grace_shows_keep_my_account(app, db, student, signed_in_student):  # noqa: F811
    signed_in_student.post("/account/delete", data={"password": PASSWORD})
    browser = app.test_client()
    sign_in(browser, email="sam@example.com")
    response = browser.get("/home")
    assert response.location.endswith("/account/deletion")
    assert b"Keep my account" in browser.get("/account/deletion").data
    browser.post("/account/keep")
    db.session.refresh(student)
    assert student.deletion_requested_at is None
    assert browser.get("/home").status_code == 200


def test_waiting_to_be_deleted_means_unreachable(app, db, tutor, student):  # noqa: F811
    tutor.tutor_profile.listed_in_search = True
    data_rights.request_deletion(tutor)
    assert app.test_client().get(f"/t/{tutor.tutor_profile.slug}").status_code == 404
    assert messaging.can_message(student, tutor) == "This conversation is unavailable."
    with pytest.raises(booking.BookingError):
        book(student, tutor)
    from app.services.search import search_tutors

    assert search_tutors("latin") == []


def test_pending_card_payment_blocks_deletion(db, tutor, student):  # noqa: F811
    session = make_past_session(db, tutor, student, status="completed")
    db.session.add(
        Payment(
            session_id=session.id,
            tutor_id=tutor.id,
            payer_id=student.id,
            amount_cents=4500,
            method="stripe",
            status="scheduled",
        )
    )
    db.session.commit()
    assert data_rights.deletion_blockers(student)
    with pytest.raises(ValueError):
        data_rights.request_deletion(student)


# --- The scheduled job -------------------------------------------------------------------


def test_nothing_is_erased_before_14_days(db, student):  # noqa: F811
    data_rights.request_deletion(student)
    assert data_rights.process_deletions(now=utcnow() + timedelta(days=13)) == 0
    assert db.session.get(User, student.id).email == "sam@example.com"


def test_erasing_a_parent(app, db, tutor):  # noqa: F811
    parent = make_user(db, email="pat@example.com", role="parent")
    connections.connect_via_invite(connections.link_invite(tutor), parent)
    kid = Learner(parent_id=parent.id, first_name="Sam", grade_level="5th grade")
    db.session.add(kid)
    db.session.commit()
    browser = app.test_client()
    sign_in(browser, email="pat@example.com")
    browser.post("/account/photo", data={"photo": (io.BytesIO(image_bytes()), "me.jpg")})
    db.session.refresh(parent)
    photo_key = parent.photo_key
    upcoming = book(parent, tutor, learner_id=kid.id)
    booking.confirm(upcoming, tutor)
    past = make_past_session(db, tutor, parent, status="completed")
    past.learner_id = kid.id
    past.location_note = "Library"
    messaging.send(parent, tutor, "Thanks for today")
    db.session.commit()

    data_rights.request_deletion(parent)
    outbox().clear()
    assert data_rights.process_deletions(now=utcnow() + timedelta(days=15)) == 1

    gone = db.session.get(User, parent.id)
    assert gone.email.endswith("@deleted.invalid") and gone.display_name == "Former client"
    assert gone.birth_year is None and gone.photo_key is None and gone.deactivated_at
    assert photos.photo_path(photo_key) is None
    assert db.session.scalar(select(Learner)) is None
    assert db.session.scalar(select(Message)).body == ""
    db.session.refresh(past)
    assert past.learner_id is None and past.location_note is None  # kept, anonymized
    db.session.refresh(upcoming)
    assert upcoming.status == "cancelled"
    assert outbox()[-1].to == "tutor@example.com"  # told about the cancellation
    entry = db.session.scalar(select(AuditLog).filter_by(action="account.deleted"))
    assert entry.target_id == parent.id and entry.details is None
    assert (
        data_rights.process_deletions(now=utcnow() + timedelta(days=30)) == 0
    )  # runs twice safely


def test_erasing_a_tutor_removes_profile_and_notes(db, tutor, student):  # noqa: F811
    connections.get_connection(tutor.id, student.id).tutor_notes = "Private"
    db.session.commit()
    data_rights.request_deletion(tutor)
    data_rights.process_deletions(now=utcnow() + timedelta(days=15))
    assert db.session.get(TutorProfile, tutor.id) is None
    connection = connections.get_connection(tutor.id, student.id)
    assert connection.status == "ended" and connection.tutor_notes is None


def test_erased_account_cannot_sign_in(app, db, student):  # noqa: F811
    data_rights.request_deletion(student)
    data_rights.process_deletions(now=utcnow() + timedelta(days=15))
    browser = app.test_client()
    response = sign_in(browser, email="sam@example.com")
    assert b"Email or password is incorrect." in response.data


def test_other_person_sees_former_client_and_message_deleted(app, db, tutor, student):  # noqa: F811
    messaging.send(student, tutor, "Bye")
    data_rights.request_deletion(student)
    data_rights.process_deletions(now=utcnow() + timedelta(days=15))
    browser = app.test_client()
    sign_in(browser, email="tutor@example.com")
    page = browser.get("/messages").get_data(as_text=True)
    assert "Former client" in page and "Message deleted" in page


def test_jobs_command_runs_deletions(app, db, student):  # noqa: F811
    student.deletion_requested_at = utcnow() - timedelta(days=20)
    db.session.commit()
    result = app.test_cli_runner().invoke(args=["run-jobs"])
    assert "delete_accounts: ok" in result.output
    assert db.session.get(User, student.id).email.endswith("@deleted.invalid")


# --- Feedback and cookies ----------------------------------------------------------------


def test_feedback_is_stored_with_the_page(app, db, signed_in_student, student):  # noqa: F811
    signed_in_student.post(
        "/feedback", data={"body": "The calendar is confusing", "from": "/sessions?view=week"}
    )
    entry = db.session.scalar(select(Feedback))
    assert entry.body == "The calendar is confusing"
    assert entry.page == "/sessions" and entry.user_id == student.id


def test_feedback_works_signed_out_and_refuses_empty(app, db):
    browser = app.test_client()
    assert browser.post("/feedback", data={"body": "  "}).status_code == 400
    browser.post("/feedback", data={"body": "Nice", "from": "https://evil.example.com"})
    entry = db.session.scalar(select(Feedback))
    assert entry.user_id is None and entry.page is None


def test_feedback_link_on_every_page(client, db, signed_in_student):
    for browser, path in [(client, "/"), (client, "/auth/login"), (signed_in_student, "/home")]:
        assert b"Send feedback" in browser.get(path).data


def test_cookie_policy_lists_exactly_whats_stored(client):
    page = client.get("/cookies").get_data(as_text=True)
    for name in ["session", "remember_token", "theme", "cookie_notice_seen"]:
        assert name in page
    assert b'id="cookie-notice"' in client.get("/").data


def test_settings_links_to_download_and_delete(db, signed_in_student):
    page = signed_in_student.get("/account").get_data(as_text=True)
    assert "Download my data" in page and "Delete account" in page
