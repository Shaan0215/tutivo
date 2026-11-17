"""Audit stage 1: pilot blockers (docs/AUDIT_AND_NEXT_BUILD.md §5)."""

import os
import threading
import time
from datetime import timedelta

import pytest

from app.jobs import run_all
from app.models import TutoringSession
from app.services import booking, connections
from app.services.email import outbox
from app.utils.timeutil import utcnow
from tests.test_auth import make_user
from tests.test_booking import book, next_slot
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)

# --- Requests that expire, held requests, and the cap (H2) ----------------------------


def _request_at(db, tutor, client, start):  # noqa: F811
    session = TutoringSession(
        tutor_id=tutor.id,
        client_id=client.id,
        subject="Latin",
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        status="requested",
        requested_by=client.id,
        mode="online",
        price_cents=4500,
    )
    db.session.add(session)
    db.session.commit()
    return session


def test_unanswered_requests_expire_and_the_client_is_told(db, tutor, student):  # noqa: F811
    soon = _request_at(db, tutor, student, utcnow() + timedelta(hours=1))
    later = _request_at(db, tutor, student, utcnow() + timedelta(days=2))
    outbox().clear()
    assert booking.expire_requests() == 1
    db.session.refresh(soon)
    db.session.refresh(later)
    assert soon.status == "declined" and soon.cancel_reason == booking.EXPIRED_REASON
    assert later.status == "requested"
    assert [m.to for m in outbox()] == ["sam@example.com"]


def test_expiring_twice_changes_nothing_more(db, tutor, student):  # noqa: F811
    _request_at(db, tutor, student, utcnow() + timedelta(hours=1))
    run_all()
    outbox().clear()
    assert run_all()["expire_requests"] == "ok"
    assert outbox() == []


def test_past_requests_expire_without_an_email(db, tutor, student):  # noqa: F811
    old = _request_at(db, tutor, student, utcnow() - timedelta(days=1))
    outbox().clear()
    booking.expire_requests()
    db.session.refresh(old)
    assert old.status == "declined"
    assert outbox() == []


def test_held_requests_do_not_hold_the_time(db, tutor, student):  # noqa: F811
    unverified = make_user(db, email="new@example.com", role="student", verified=False)
    connections.connect_via_invite(connections.link_invite(tutor), unverified)
    start = next_slot(tutor)
    held = book(unverified, tutor, start=start)
    # The verified student can still have that time.
    taken = book(student, tutor, start=start)
    assert taken.status == "requested"
    booking.confirm(taken, tutor)
    # When the first person confirms their email, their request is declined, not sent.
    from app.services import accounts

    outbox().clear()
    accounts.mark_verified(unverified)
    db.session.refresh(held)
    assert held.status == "declined" and held.cancel_reason == booking.TAKEN_REASON
    assert [m.to for m in outbox()] == ["new@example.com"]


def test_a_client_can_have_three_requests_waiting(db, tutor, student):  # noqa: F811
    for index in range(3):
        book(student, tutor, start=next_slot(tutor, index=index * 4))
    with pytest.raises(booking.BookingError, match="3 requests waiting"):
        book(student, tutor, start=next_slot(tutor, index=20))


# --- Two bookings at the same instant (M1) ---------------------------------------------


@pytest.mark.skipif(
    not (os.environ.get("TEST_DATABASE_URL") or "").startswith("postgresql"),
    reason="Needs PostgreSQL: SQLite already allows only one writer at a time.",
)
def test_two_people_cannot_book_one_slot_at_the_same_instant(app, db, tutor, student, monkeypatch):  # noqa: F811
    other = make_user(db, email="other@example.com", role="student")
    connections.connect_via_invite(connections.link_invite(tutor), other)
    start = next_slot(tutor)
    tutor_id, ids = tutor.id, (student.id, other.id)
    real_is_open = booking.is_open

    def slow_is_open(*args, **kwargs):
        # Widen the gap between "is it open?" and saving, so both would pass without the lock.
        result = real_is_open(*args, **kwargs)
        time.sleep(0.3)
        return result

    monkeypatch.setattr(booking, "is_open", slow_is_open)
    outcomes = []

    def attempt(client_id):
        with app.app_context():
            from app.extensions import db as thread_db
            from app.models import User

            try:
                booking.request_session(
                    thread_db.session.get(User, client_id),
                    thread_db.session.get(User, tutor_id),
                    start=start,
                    minutes=60,
                    subject="Latin",
                    mode="online",
                )
                outcomes.append("booked")
            except booking.BookingError:
                thread_db.session.rollback()
                outcomes.append("refused")
            finally:
                thread_db.session.remove()

    threads = [threading.Thread(target=attempt, args=(client_id,)) for client_id in ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(outcomes) == ["booked", "refused"]


# --- Error pages (M2) -------------------------------------------------------------------


def test_an_expired_form_gets_a_plain_explanation(app, db):
    app.config["WTF_CSRF_ENABLED"] = True
    response = app.test_client().post(
        "/auth/login", data={"email": "a@example.com", "password": "x"}
    )
    assert response.status_code == 400
    assert b"This form expired" in response.data
    assert b"Nothing was changed" in response.data


def test_wrong_method_and_too_large_have_pages(app, db):
    client = app.test_client()
    response = client.get("/auth/logout")
    assert response.status_code == 405 and b"opened this way" in response.data
    app.config["MAX_CONTENT_LENGTH"] = 10
    response = client.post("/feedback", data={"body": "x" * 100})
    assert response.status_code == 413 and b"5 MB" in response.data


def test_go_back_only_links_to_this_site(app, db):
    client = app.test_client()
    response = client.get("/auth/logout", headers={"Referer": "https://evil.example/x"})
    assert b'href="/"' in response.data
    response = client.get("/auth/logout", headers={"Referer": "http://localhost/sessions"})
    assert b'href="/sessions"' in response.data


# --- Show earlier (M3) -------------------------------------------------------------------


def test_past_sessions_page_through_earlier_ones(app, db, tutor, student):  # noqa: F811
    from app.blueprints.sessions.routes import PAGE
    from tests.test_auth import sign_in

    start = utcnow() - timedelta(days=400)
    for day in range(PAGE + 5):
        moment = start + timedelta(days=day)
        db.session.add(
            TutoringSession(
                tutor_id=tutor.id,
                client_id=student.id,
                subject="Latin",
                starts_at=moment,
                ends_at=moment + timedelta(hours=1),
                status="completed",
                requested_by=student.id,
                mode="online",
                price_cents=0,
            )
        )
    db.session.commit()
    browser = app.test_client()
    sign_in(browser, email="tutor@example.com")
    first = browser.get("/sessions?view=past").get_data(as_text=True)
    assert first.count('class="agenda-row"') == PAGE
    assert f"show={PAGE * 2}" in first and "Show earlier sessions" in first
    second = browser.get(f"/sessions?view=past&show={PAGE * 2}").get_data(as_text=True)
    assert second.count('class="agenda-row"') == PAGE + 5
    assert "Show earlier" not in second


def test_long_threads_show_earlier_messages(app, db, tutor, student):  # noqa: F811
    from app.blueprints.messages.routes import PAGE
    from app.services import messaging
    from tests.test_auth import sign_in

    conversation = messaging.get_or_create_conversation(tutor.id, student.id)
    from app.models import Message

    for index in range(PAGE + 3):
        db.session.add(
            Message(conversation_id=conversation.id, sender_id=student.id, body=f"Note {index}")
        )
    db.session.commit()
    browser = app.test_client()
    sign_in(browser, email="tutor@example.com")
    page = browser.get(f"/messages/with/{student.id}").get_data(as_text=True)
    assert "Show earlier messages" in page and "Note 2<" not in page and "Note 3<" in page
    page = browser.get(f"/messages/with/{student.id}?show={PAGE * 2}").get_data(as_text=True)
    assert "Show earlier messages" not in page and "Note 0<" in page


# --- Search lists only bookable tutors (M6) and escapes wildcards (L3) --------------------


def test_search_skips_tutors_who_cannot_be_booked(db):
    from app.services.search import search_tutors
    from tests.test_connections import make_tutor

    ready = make_tutor(db, email="ready@example.com")
    unfinished = make_tutor(db, email="unfinished@example.com", setup_completed_at=None)
    no_subjects = make_tutor(db, email="nosubjects@example.com", subjects=())
    unconfirmed = make_tutor(db, email="unconfirmed@example.com")
    unconfirmed.email_verified_at = None
    db.session.commit()
    found = {p.user_id for p in search_tutors()}
    assert ready.id in found
    assert not found & {unfinished.id, no_subjects.id, unconfirmed.id}


def test_search_wildcards_match_only_themselves(db):
    from app.services.search import search_tutors
    from tests.test_connections import make_tutor

    make_tutor(db, email="latin@example.com", subjects=("Latin",))
    assert search_tutors(subject="%") == []
    assert search_tutors(subject="_atin") == []
    assert len(search_tutors(subject="atin")) == 1


# --- Small fixes: signup race (M7), health check (L4), icons (L1) ---------------------------


def test_signing_up_twice_at_once_does_not_crash(app, db, monkeypatch):
    from app.services import accounts

    # The second signup's existence check misses the first (they ran together).
    context = app.test_request_context()
    context.push()
    accounts.sign_up(
        role="student",
        email="twin@example.com",
        password="a long password",
        first_name="Sam",
        last_name="Demo",
        birth_month=1,
        birth_year=2000,
        timezone="America/New_York",
    )
    monkeypatch.setattr(accounts, "find_by_email", lambda email: None)
    again = accounts.sign_up(
        role="student",
        email="twin@example.com",
        password="a long password",
        first_name="Sam",
        last_name="Demo",
        birth_month=1,
        birth_year=2000,
        timezone="America/New_York",
    )
    assert again is None
    context.pop()


def test_health_check(app, db):
    response = app.test_client().get("/healthz")
    assert response.status_code == 200 and response.json == {"status": "ok"}


def test_every_page_has_an_icon(app, db):
    page = app.test_client().get("/").get_data(as_text=True)
    assert 'rel="icon"' in page and 'rel="apple-touch-icon"' in page
    assert app.test_client().get("/static/icons/favicon.svg").status_code == 200


def test_profiles_say_when_there_are_no_open_times(app, db):
    from app.models import AvailabilityRule
    from tests.test_connections import make_tutor

    tutor = make_tutor(db)  # noqa: F811
    slug = tutor.tutor_profile.slug
    assert "No open times yet" in app.test_client().get(f"/t/{slug}").get_data(as_text=True)
    db.session.add(
        AvailabilityRule(tutor_id=tutor.id, weekday=0, start_minute=900, end_minute=1000)
    )
    db.session.commit()
    assert "No open times yet" not in app.test_client().get(f"/t/{slug}").get_data(as_text=True)
