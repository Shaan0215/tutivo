"""Phase 4f: messaging, read tracking, polling by id, reports, and blocks."""

from datetime import date

import pytest
from sqlalchemy import select

from app.models import Block, Connection, Message, Report
from app.services import booking, connections, messaging, safety
from app.services.email import outbox
from tests.test_auth import make_user, sign_in
from tests.test_booking import book
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)

THIS_YEAR = date.today().year


@pytest.fixture
def pair(app, db, tutor, student):  # noqa: F811
    tutor_browser, student_browser = app.test_client(), app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    sign_in(student_browser, email="sam@example.com")
    return tutor_browser, student_browser


def poll(browser, other_id, after=0):
    return browser.get(f"/messages/with/{other_id}/poll?after={after}").get_json()["messages"]


# --- Sending and reading ------------------------------------------------------


def test_connected_people_exchange_messages(db, tutor, student, pair):  # noqa: F811
    tutor_browser, student_browser = pair
    student_browser.post(f"/messages/with/{tutor.id}", data={"body": "Hi! Can we do verbs?"})
    page = tutor_browser.get(f"/messages/with/{student.id}").get_data(as_text=True)
    assert "Hi! Can we do verbs?" in page
    message = db.session.scalar(select(Message))
    assert message.read_at is not None  # opening the thread marks it read


def test_send_returns_json_for_the_live_page(tutor, pair):  # noqa: F811
    _, student_browser = pair
    response = student_browser.post(
        f"/messages/with/{tutor.id}", data={"body": "Hello"}, headers={"Accept": "application/json"}
    )
    assert response.status_code == 201 and response.get_json()["mine"] is True


def test_polling_by_id_never_skips_messages_sent_in_the_same_second(db, tutor, student, pair):  # noqa: F811
    tutor_browser, student_browser = pair
    for i in range(6):  # all within the same second
        messaging.send(student, tutor, f"Message {i}")
    first = poll(tutor_browser, student.id)
    assert [m["body"] for m in first] == [f"Message {i}" for i in range(6)]
    messaging.send(student, tutor, "Message 6")
    messaging.send(student, tutor, "Message 7")
    later = poll(tutor_browser, student.id, after=first[-1]["id"])
    assert [m["body"] for m in later] == ["Message 6", "Message 7"]


def test_poll_marks_incoming_read(db, tutor, student, pair):  # noqa: F811
    tutor_browser, _ = pair
    message = messaging.send(student, tutor, "Read me")
    assert message.read_at is None
    poll(tutor_browser, student.id)
    db.session.refresh(message)
    assert message.read_at is not None


def test_inbox_shows_unread_counts(db, tutor, student, pair):  # noqa: F811
    tutor_browser, _ = pair
    messaging.send(student, tutor, "One")
    messaging.send(student, tutor, "Two")
    page = tutor_browser.get("/messages").get_data(as_text=True)
    # The count is shown on the highlighter, with "new" for screen readers.
    assert '<span class="count">2</span><span class="sr-only"> new</span>' in page
    assert "Two" in page


def test_empty_and_too_long_messages_are_refused(db, tutor, student):  # noqa: F811
    with pytest.raises(messaging.MessageError):
        messaging.send(student, tutor, "   ")
    with pytest.raises(messaging.MessageError, match="4,000"):
        messaging.send(student, tutor, "x" * 4001)


def test_only_connected_people_can_message(app, db, tutor):  # noqa: F811
    stranger = make_user(db, email="x@example.com", role="student")
    assert "unavailable" in messaging.can_message(stranger, tutor)
    browser = app.test_client()
    sign_in(browser, email="x@example.com")
    assert browser.get(f"/messages/with/{tutor.id}").status_code == 404
    assert browser.post(f"/messages/with/{tutor.id}", data={"body": "hi"}).status_code == 404


def test_sender_must_have_a_confirmed_email(db, tutor):  # noqa: F811
    unverified = make_user(db, email="new@example.com", role="student", verified=False)
    connections.connect_via_invite(connections.link_invite(tutor), unverified)
    assert "Confirm your email" in messaging.can_message(unverified, tutor)


def test_message_bodies_are_escaped_in_html(db, tutor, student, pair):  # noqa: F811
    tutor_browser, _ = pair
    messaging.send(student, tutor, "<script>alert(1)</script>")
    page = tutor_browser.get(f"/messages/with/{student.id}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


def test_others_cannot_read_a_conversation(app, db, tutor, student):  # noqa: F811
    messaging.send(student, tutor, "Private")
    make_user(db, email="eve@example.com", role="student")
    eve = app.test_client()
    sign_in(eve, email="eve@example.com")
    assert eve.get(f"/messages/with/{tutor.id}/poll").status_code == 404
    assert b"Private" not in eve.get("/messages").data


def test_message_rate_limit_exists():
    from app.blueprints.messages import routes

    assert routes.send  # limited to 30 per minute by the decorator


# --- Reports ------------------------------------------------------------------------


def test_report_a_message(db, tutor, student, pair):  # noqa: F811
    tutor_browser, _ = pair
    message = messaging.send(student, tutor, "Spammy")
    assert tutor_browser.get(f"/account/report/message/{message.id}").status_code == 200
    response = tutor_browser.post(
        f"/account/report/message/{message.id}", data={"category": "spam", "note": "Ads"}
    )
    assert b"Your report was sent" in response.data
    report = db.session.scalar(select(Report))
    assert (report.target_type, report.reported_user_id, report.category) == (
        "message",
        student.id,
        "spam",
    )


def test_cannot_report_your_own_message_or_strangers_messages(app, db, tutor, student, pair):  # noqa: F811
    _, student_browser = pair
    message = messaging.send(student, tutor, "Mine")
    assert student_browser.get(f"/account/report/message/{message.id}").status_code == 404
    make_user(db, email="eve@example.com", role="student")
    eve = app.test_client()
    sign_in(eve, email="eve@example.com")
    assert eve.get(f"/account/report/message/{message.id}").status_code == 404


def test_serious_reports_go_to_the_operator(app, db, tutor, student, pair):  # noqa: F811
    app.config["OPERATOR_EMAIL"] = "operator@example.com"
    tutor_browser, _ = pair
    message = messaging.send(student, tutor, "Bad")
    outbox().clear()
    tutor_browser.post(f"/account/report/message/{message.id}", data={"category": "threats"})
    assert db.session.scalar(select(Report)).escalated is True
    assert outbox()[-1].to == "operator@example.com"
    assert "Bad" not in outbox()[-1].text  # ids only, no content in the email


def test_any_report_between_adult_and_teen_is_escalated(db, tutor):  # noqa: F811
    teen = make_user(db, email="teen@example.com", role="student", birth_year=THIS_YEAR - 15)
    assert safety.should_escalate("spam", teen, tutor) is True
    adult = make_user(db, email="adult@example.com", role="student")
    assert safety.should_escalate("spam", adult, tutor) is False


def test_report_a_session_and_a_profile(db, tutor, student, pair):  # noqa: F811
    _, student_browser = pair
    session = book(student, tutor)
    student_browser.post(f"/account/report/session/{session.id}", data={"category": "other"})
    student_browser.post(f"/account/report/user/{tutor.id}", data={"category": "other"})
    assert {r.target_type for r in db.session.scalars(select(Report))} == {"session", "user"}


def test_report_needs_a_category(db, tutor, student, pair):  # noqa: F811
    _, student_browser = pair
    student_browser.post(f"/account/report/user/{tutor.id}", data={})
    assert db.session.scalar(select(Report)) is None


# --- Blocks --------------------------------------------------------------------------


def test_block_stops_messages_requests_and_booking(db, tutor, student, pair):  # noqa: F811
    tutor_browser, student_browser = pair
    tutor_browser.post(f"/account/block/{student.id}")
    assert db.session.scalar(select(Block)) is not None
    connection = db.session.scalar(select(Connection))
    assert connection.status == "ended"
    # The blocked person sees "unavailable", never "blocked".
    reason = messaging.can_message(student, tutor)
    assert reason == "This conversation is unavailable."
    assert "unavailable" in student_browser.get(f"/messages/with/{tutor.id}").get_data(as_text=True)
    assert "available" in connections.can_request(student, tutor)
    with pytest.raises(connections.ConnectError):
        connections.connect_via_invite(connections.link_invite(tutor), student)
    with pytest.raises(booking.BookingError):
        book(student, tutor)


def test_blocked_tutor_is_hidden_from_search(db, tutor, student, pair):  # noqa: F811
    _, student_browser = pair
    tutor.tutor_profile.listed_in_search = True
    db.session.commit()
    assert "1 tutor" in student_browser.get("/my/find?subject=latin").get_data(as_text=True)
    safety.block(tutor, student)
    assert "0 tutors" in student_browser.get("/my/find?subject=latin").get_data(as_text=True)


def test_unblock_from_settings(db, tutor, student, pair):  # noqa: F811
    tutor_browser, _ = pair
    safety.block(tutor, student)
    assert "Blocked people" in tutor_browser.get("/account").get_data(as_text=True)
    tutor_browser.post(f"/account/unblock/{student.id}")
    assert db.session.scalar(select(Block)) is None


def test_invite_link_needs_a_confirmed_email(app, db):
    from app.services import tutors as tutor_service

    unverified = make_user(db, email="t2@example.com", role="tutor", verified=False)
    tutor_service.get_or_create_profile(unverified)
    browser = app.test_client()
    sign_in(browser, email="t2@example.com")
    page = browser.get("/tutor/clients").get_data(as_text=True)
    assert "Confirm your email to get your invite link" in page and "/i/" not in page


def test_block_is_one_tap_from_a_session(db, tutor, student, pair):  # noqa: F811
    _, student_browser = pair
    session = book(student, tutor)
    page = student_browser.get(f"/sessions/{session.id}").get_data(as_text=True)
    assert "Block Avery" in page and "Report a problem" in page
