"""Phase 4d: booking, the three original checks, prices, and the session lifecycle."""

import re
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import Learner, TutoringSession
from app.services import availability, booking, connections
from app.services import tutors as tutor_service
from app.services.email import outbox
from app.utils.timeutil import utcnow
from tests.test_auth import make_user, sign_in


@pytest.fixture
def tutor(db):
    user = make_user(db, email="tutor@example.com", role="tutor")
    user.first_name, user.last_name = "Avery", "Demo"
    profile = tutor_service.get_or_create_profile(user)
    tutor_service.add_subject(profile, "Latin", None)
    tutor_service.add_subject(profile, "Greek", None)
    profile.payment_mode, profile.rate_cents = "manual", 4500
    profile.min_notice_hours, profile.buffer_minutes = 0, 0
    profile.cancellation_policy_text = "Please cancel a day ahead."
    profile.setup_completed_at = utcnow()
    for day in range(7):
        availability.add_rule(user.id, day, 0, 1440)
    db.session.commit()
    return user


@pytest.fixture
def student(db, tutor):
    user = make_user(db, email="sam@example.com", role="student")
    connections.connect_via_invite(connections.link_invite(tutor), user)
    return user


def next_slot(tutor, minutes=60, index=2):
    return booking.bookable_slots(tutor, minutes)[index].starts_at


def book(client_user, tutor, **overrides):
    args = {
        "start": next_slot(tutor),
        "minutes": 60,
        "subject": "Latin",
        "mode": "online",
    }
    args.update(overrides)
    return booking.request_session(client_user, tutor, **args)


def make_past_session(db, tutor, client_user, status="confirmed"):
    start = utcnow() - timedelta(minutes=30)
    session = TutoringSession(
        tutor_id=tutor.id,
        client_id=client_user.id,
        subject="Latin",
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        status=status,
        requested_by=client_user.id,
        mode="online",
        price_cents=4500,
    )
    db.session.add(session)
    db.session.commit()
    return session


# --- Prices --------------------------------------------------------------------


@pytest.mark.parametrize("minutes, cents", [(30, 2250), (45, 3375), (60, 4500), (90, 6750)])
def test_quote_is_rate_times_length(db, tutor, minutes, cents):
    assert booking.quote(tutor, minutes) == (cents, 4500)


def test_fixed_price_wins_and_free_mode_is_zero(db, tutor):
    tutor.tutor_profile.fixed_prices = {"60": 4000}
    assert booking.quote(tutor, 60)[0] == 4000
    tutor.tutor_profile.payment_mode = "free"
    assert booking.quote(tutor, 60) == (0, None)


def test_price_shown_equals_price_recorded(client, db, tutor, student):
    """PLAN.md §2.1 and TRUST_AND_SAFETY.md §7: no hidden fees, ever."""
    sign_in(client, email="sam@example.com")
    start = next_slot(tutor, 45)
    page = client.get(
        f"/sessions/book/{tutor.id}/review?start={int(start.timestamp())}&minutes=45"
    ).get_data(as_text=True)
    shown = re.search(r'name="expected_price"[^>]*value="(\d+)"', page) or re.search(
        r'value="(\d+)"[^>]*name="expected_price"', page
    )
    shown_cents = int(shown.group(1))
    assert "$33.75" in page and shown_cents == 3375
    client.post(
        f"/sessions/book/{tutor.id}/review",
        data={
            "start": int(start.timestamp()),
            "minutes": 45,
            "expected_price": shown_cents,
            "subject": "Latin",
            "mode": "online",
        },
    )
    session = db.session.scalar(select(TutoringSession))
    assert session.price_cents == shown_cents == 3375
    assert session.rate_cents_snapshot == 4500


def test_price_change_between_review_and_request_is_caught(db, tutor, student):
    start = next_slot(tutor)
    tutor.tutor_profile.rate_cents = 6000
    db.session.commit()
    with pytest.raises(booking.BookingError, match="price changed"):
        book(student, tutor, start=start, expected_price_cents=4500)


def test_rate_snapshot_survives_a_rate_change(db, tutor, student):
    session = book(student, tutor)
    tutor.tutor_profile.rate_cents = 9900
    db.session.commit()
    db.session.refresh(session)
    assert session.price_cents == 4500 and session.rate_cents_snapshot == 4500


def test_free_mode_session_pages_show_no_money(client, db, tutor, student):
    tutor.tutor_profile.payment_mode = "free"
    db.session.commit()
    session = book(student, tutor)
    assert session.price_cents == 0
    sign_in(client, email="sam@example.com")
    assert "$" not in client.get(f"/sessions/{session.id}").get_data(as_text=True)


# --- The three original checks (plus notice and buffer) -------------------------


def test_must_be_connected(db, tutor):
    stranger = make_user(db, email="x@example.com", role="student")
    with pytest.raises(booking.BookingError, match="connected"):
        book(stranger, tutor)


def test_time_must_be_open_and_in_the_future(db, tutor, student):
    with pytest.raises(booking.BookingError, match="no longer open"):
        book(student, tutor, start=utcnow() - timedelta(hours=1))
    odd = next_slot(tutor) + timedelta(minutes=7)  # not a slot boundary
    with pytest.raises(booking.BookingError, match="no longer open"):
        book(student, tutor, start=odd)


def test_no_overlap_with_another_session(db, tutor, student):
    other = make_user(db, email="other@example.com", role="student")
    connections.connect_via_invite(connections.link_invite(tutor), other)
    start = next_slot(tutor)
    book(student, tutor, start=start)
    with pytest.raises(booking.BookingError, match="no longer open"):
        book(other, tutor, start=start + timedelta(minutes=30))


def test_buffer_and_notice_are_enforced_on_the_server(db, tutor, student):
    start = next_slot(tutor, index=4)
    book(student, tutor, start=start)
    tutor.tutor_profile.buffer_minutes = 30
    db.session.commit()
    with pytest.raises(booking.BookingError):
        book(student, tutor, start=start + timedelta(hours=1))  # right after: inside the break
    tutor.tutor_profile.min_notice_hours = 48
    db.session.commit()
    with pytest.raises(booking.BookingError):
        book(
            student, tutor, start=booking.bookable_slots(tutor, 60)[0].starts_at - timedelta(days=2)
        )


def test_subject_mode_and_length_must_be_valid(db, tutor, student):
    with pytest.raises(booking.BookingError):
        book(student, tutor, subject="Chemistry")
    with pytest.raises(booking.BookingError):
        book(student, tutor, mode="in_person")  # tutor is online only
    with pytest.raises(booking.BookingError):
        book(student, tutor, minutes=20)


def test_parent_must_choose_their_own_learner(db, tutor):
    parent = make_user(db, email="pat@example.com", role="parent")
    connections.connect_via_invite(connections.link_invite(tutor), parent)
    with pytest.raises(booking.BookingError, match="learner"):
        book(parent, tutor)
    other_parent = make_user(db, email="op@example.com", role="parent")
    stranger_kid = Learner(parent_id=other_parent.id, first_name="Jo", grade_level="5th grade")
    own_kid = Learner(parent_id=parent.id, first_name="Sam", grade_level="5th grade")
    db.session.add_all([stranger_kid, own_kid])
    db.session.commit()
    with pytest.raises(booking.BookingError, match="learner"):
        book(parent, tutor, learner_id=stranger_kid.id)
    session = book(parent, tutor, learner_id=own_kid.id)
    assert session.learner_id == own_kid.id


# --- Requests, auto-confirm, held requests --------------------------------------


def test_request_emails_the_tutor(db, tutor, student):
    outbox().clear()
    session = book(student, tutor)
    assert session.status == "requested"
    assert outbox()[-1].to == "tutor@example.com"
    assert "Confirm or decline" in outbox()[-1].text


def test_auto_confirm(db, tutor, student):
    tutor.tutor_profile.auto_confirm = True
    db.session.commit()
    outbox().clear()
    session = book(student, tutor)
    assert session.status == "confirmed"
    assert {m.to for m in outbox()} == {"tutor@example.com", "sam@example.com"}


def test_unverified_request_is_held_until_email_confirmed(app, db, tutor):
    from app.services import accounts

    unverified = make_user(db, email="new@example.com", role="student", verified=False)
    connections.connect_via_invite(connections.link_invite(tutor), unverified)
    outbox().clear()
    session = book(unverified, tutor)
    assert outbox() == []  # nothing sent to the tutor yet
    assert not booking.visible_to_tutor(session)
    tutor_browser = app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    assert tutor_browser.get(f"/sessions/{session.id}").status_code == 404
    accounts.mark_verified(unverified)
    assert outbox()[-1].to == "tutor@example.com"
    assert tutor_browser.get(f"/sessions/{session.id}").status_code == 200


# --- Lifecycle ----------------------------------------------------------------------


def test_tutor_confirms_and_client_is_emailed(db, tutor, student):
    session = book(student, tutor)
    outbox().clear()
    booking.confirm(session, tutor)
    assert session.status == "confirmed" and outbox()[-1].to == "sam@example.com"


def test_client_cannot_confirm_their_own_request(db, tutor, student):
    session = book(student, tutor)
    with pytest.raises(booking.BookingError):
        booking.confirm(session, student)


def test_decline(db, tutor, student):
    session = book(student, tutor)
    booking.decline(session, tutor)
    assert session.status == "declined"


def test_cancel_records_who_why_and_late(db, tutor, student):
    tutor.tutor_profile.late_cancel_hours = 168
    session = book(student, tutor)
    booking.confirm(session, tutor)
    outbox().clear()
    booking.cancel(session, student, "Sick")
    assert session.status == "cancelled"
    assert session.cancelled_by == student.id and session.cancel_reason == "Sick"
    assert session.is_late_cancel is True
    assert outbox()[-1].to == "tutor@example.com" and "late cancellation" in outbox()[-1].text


def test_cancel_outside_the_window_is_not_late(db, tutor, student):
    tutor.tutor_profile.late_cancel_hours = 0
    session = book(student, tutor)
    booking.confirm(session, tutor)
    booking.cancel(session, tutor)
    assert session.is_late_cancel is False


def test_cannot_cancel_after_start(db, tutor, student):
    session = make_past_session(db, tutor, student)
    with pytest.raises(booking.BookingError, match="before they start"):
        booking.cancel(session, student)


def test_complete_and_no_show_only_after_start_and_only_tutor(db, tutor, student):
    future = book(student, tutor)
    booking.confirm(future, tutor)
    with pytest.raises(booking.BookingError):
        booking.complete(future, tutor)
    past = make_past_session(db, tutor, student)
    with pytest.raises(booking.BookingError):
        booking.complete(past, student)
    booking.complete(past, tutor)
    assert past.status == "completed"
    other = make_past_session(db, tutor, student)
    booking.no_show(other, tutor)
    assert other.status == "no_show"


def test_summary_is_tutor_written_client_readable(app, client, db, tutor, student):
    past = make_past_session(db, tutor, student, status="completed")
    with pytest.raises(booking.BookingError):
        booking.save_summary(past, student, "I did great")
    booking.save_summary(past, tutor, "Covered the ablative.")
    sign_in(client, email="sam@example.com")
    page = client.get(f"/sessions/{past.id}").get_data(as_text=True)
    assert "Covered the ablative." in page and 'name="summary"' not in page


def test_topics_are_client_written(db, tutor, student):
    session = book(student, tutor)
    with pytest.raises(booking.BookingError):
        booking.save_topics(session, tutor, "x")
    booking.save_topics(session, student, "Third declension")
    assert session.topics_requested == "Third declension"


def test_meeting_link_must_be_https(client, db, tutor, student):
    session = book(student, tutor)
    sign_in(client, email="tutor@example.com")
    client.post(
        f"/sessions/{session.id}/place", data={"meeting_link": "javascript://x.com/%0Aalert(1)"}
    )
    db.session.refresh(session)
    assert session.meeting_link is None
    client.post(
        f"/sessions/{session.id}/place", data={"meeting_link": "https://meet.example.com/abc"}
    )
    db.session.refresh(session)
    assert session.meeting_link == "https://meet.example.com/abc"


def test_strangers_get_404(app, db, tutor, student):
    session = book(student, tutor)
    make_user(db, email="eve@example.com", role="student")
    eve = app.test_client()
    sign_in(eve, email="eve@example.com")
    for path in [f"/sessions/{session.id}", f"/sessions/{session.id}/calendar.ics"]:
        assert eve.get(path).status_code == 404
    assert eve.post(f"/sessions/{session.id}/cancel").status_code == 404


# --- Rescheduling ---------------------------------------------------------------------


def test_reschedule_propose_and_accept(db, tutor, student):
    session = book(student, tutor)
    booking.confirm(session, tutor)
    new_start = next_slot(tutor, index=8)
    outbox().clear()
    proposal = booking.propose(session, student, new_start)
    assert outbox()[-1].to == "tutor@example.com"
    with pytest.raises(booking.BookingError, match="already a new time"):
        booking.propose(session, tutor, next_slot(tutor, index=10))
    with pytest.raises(booking.BookingError):
        booking.answer_proposal(proposal, student, accept=True)  # proposer can't accept
    booking.answer_proposal(proposal, tutor, accept=True)
    assert session.starts_at == new_start and proposal.status == "accepted"
    assert session.status == "confirmed"


def test_reschedule_decline_keeps_the_time(db, tutor, student):
    session = book(student, tutor)
    original = session.starts_at
    proposal = booking.propose(session, tutor, next_slot(tutor, index=8))
    booking.answer_proposal(proposal, student, accept=False)
    assert session.starts_at == original and proposal.status == "declined"


def test_reschedule_rechecks_overlap_when_accepting(db, tutor, student):
    other = make_user(db, email="other@example.com", role="student")
    connections.connect_via_invite(connections.link_invite(tutor), other)
    session = book(student, tutor)
    target = next_slot(tutor, index=8)
    proposal = booking.propose(session, student, target)
    book(other, tutor, start=target)  # someone takes that time first
    with pytest.raises(booking.BookingError, match="no longer open"):
        booking.answer_proposal(proposal, tutor, accept=True)


def test_withdraw_proposal(db, tutor, student):
    session = book(student, tutor)
    proposal = booking.propose(session, student, next_slot(tutor, index=8))
    booking.withdraw_proposal(proposal, student)
    assert proposal.status == "withdrawn" and session.open_proposal is None


# --- Calendar file and pages ----------------------------------------------------------


def test_calendar_file(client, db, tutor, student):
    session = book(student, tutor)
    booking.confirm(session, tutor)
    sign_in(client, email="sam@example.com")
    response = client.get(f"/sessions/{session.id}/calendar.ics")
    text = response.get_data(as_text=True)
    assert response.mimetype == "text/calendar"
    assert "BEGIN:VEVENT" in text and "SUMMARY:Latin with Avery Demo" in text
    assert session.starts_at.strftime("DTSTART:%Y%m%dT%H%M%SZ") in text


def test_calendar_file_text_cant_add_lines(db, tutor, student):
    """Phase 7 security pass: a typed line break can't start a new field."""
    session = book(student, tutor, mode="online")
    session.meeting_link = "https://meet.example.com/x\r\nATTENDEE:evil@example.com\rURL:x"
    db.session.commit()
    lines = booking.calendar_file(session, student).split("\r\n")
    assert not any(line.startswith(("ATTENDEE", "URL")) for line in lines)
    assert all("\r" not in line and "\n" not in line for line in lines)


def test_booking_pages_flow(client, db, tutor, student):
    sign_in(client, email="sam@example.com")
    assert b"Book" in client.get("/my/tutors").data
    page = client.get(f"/sessions/book/{tutor.id}?minutes=30").get_data(as_text=True)
    assert "$22.50 for 30 minutes" in page
    assert client.get(f"/sessions/book/{tutor.id}/review").status_code == 302  # no time picked
    assert client.get("/sessions").status_code == 200


def test_cannot_book_an_unconnected_tutor_page(client, db, tutor):
    make_user(db, email="x@example.com", role="student")
    sign_in(client, email="x@example.com")
    assert client.get(f"/sessions/book/{tutor.id}").status_code == 404


def test_session_list_shows_upcoming_and_past(client, db, tutor, student):
    book(student, tutor)
    make_past_session(db, tutor, student, status="completed")
    sign_in(client, email="sam@example.com")
    upcoming = client.get("/sessions").get_data(as_text=True)
    past = client.get("/sessions?view=past").get_data(as_text=True)
    assert "Pending" in upcoming and "Completed" not in upcoming
    assert "Completed" in past
