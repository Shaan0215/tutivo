"""Phase 4e: home screens, one-tap actions, and the calendar."""

from datetime import date, timedelta

import pytest

from app.services import booking, calendar, connections
from app.utils.timeutil import utc_to_local
from tests.test_auth import make_user, sign_in
from tests.test_booking import book, make_past_session, next_slot
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)


@pytest.fixture
def tutor_browser(app, tutor):  # noqa: F811
    tutor.tutor_profile.setup_completed_at = tutor.created_at
    from app.extensions import db

    db.session.commit()
    browser = app.test_client()
    sign_in(browser, email="tutor@example.com")
    return browser


def test_everyone_lands_on_home(client, db, student):  # noqa: F811
    response = sign_in(client, email="sam@example.com")
    assert response.location.endswith("/home")
    assert client.get("/home").status_code == 200


def test_tutor_confirms_in_one_tap_from_home(db, tutor, student, tutor_browser):  # noqa: F811
    session = book(student, tutor)
    page = tutor_browser.get("/home").get_data(as_text=True)
    assert "Needs you" in page and "Latin with Ana Lopez" in page
    response = tutor_browser.post(f"/sessions/{session.id}/confirm", data={"next": "home"})
    assert response.location.endswith("/home")  # back where they tapped
    db.session.refresh(session)
    assert session.status == "confirmed"
    page = tutor_browser.get("/home").get_data(as_text=True)
    assert "Needs you" not in page and "Next session" in page


def test_mark_completed_in_one_tap_from_home(db, tutor, student, tutor_browser):  # noqa: F811
    past = make_past_session(db, tutor, student)
    assert "Mark completed" in tutor_browser.get("/home").get_data(as_text=True)
    tutor_browser.post(f"/sessions/{past.id}/complete", data={"next": "home"})
    db.session.refresh(past)
    assert past.status == "completed"


def test_connection_requests_and_proposals_on_tutor_home(db, tutor, tutor_browser):  # noqa: F811
    asker = make_user(db, email="ask@example.com", role="student")
    connection = connections.request_connection(asker, tutor)
    page = tutor_browser.get("/home").get_data(as_text=True)
    assert "Wants to connect" in page
    response = tutor_browser.post(
        f"/tutor/connections/{connection.id}/accept", data={"next": "home"}
    )
    assert response.location.endswith("/home")
    session = book(asker, tutor)
    booking.confirm(session, tutor)
    booking.propose(session, asker, next_slot(tutor, index=8))
    assert "Asked to move to" in tutor_browser.get("/home").get_data(as_text=True)


def test_held_request_is_not_on_tutor_home(db, tutor, tutor_browser):  # noqa: F811
    unverified = make_user(db, email="new@example.com", role="student", verified=False)
    connections.connect_via_invite(connections.link_invite(tutor), unverified)
    book(unverified, tutor)
    assert "Needs you" not in tutor_browser.get("/home").get_data(as_text=True)


def test_tutor_home_checklist_and_invite_link(db, tutor, tutor_browser):  # noqa: F811
    page = tutor_browser.get("/home").get_data(as_text=True)
    assert "Your invite link" in page and "/i/" in page
    assert "Add a headline" in page  # still to do
    assert "Set your open times" not in page or "(done)" in page


def test_unfinished_setup_goes_to_setup(app, db):
    make_user(db, email="fresh@example.com", role="tutor")
    browser = app.test_client()
    sign_in(browser, email="fresh@example.com")
    assert browser.get("/home").location.endswith("/tutor/setup")


def test_client_home(client, db, tutor, student):  # noqa: F811
    session = book(student, tutor)
    booking.confirm(session, tutor)
    done = make_past_session(db, tutor, student, status="completed")
    booking.save_summary(done, tutor, "Worked on the ablative absolute.")
    sign_in(client, email="sam@example.com")
    page = client.get("/home").get_data(as_text=True)
    assert "Next session" in page and "Latin with Avery Demo" in page
    assert "Recent summaries" in page and "ablative absolute" in page
    assert "Book a session with Avery" in page


def test_client_answers_a_proposal_from_home(client, db, tutor, student):  # noqa: F811
    session = book(student, tutor)
    booking.confirm(session, tutor)
    new_start = next_slot(tutor, index=8)
    proposal = booking.propose(session, tutor, new_start)
    sign_in(client, email="sam@example.com")
    assert "Asked to move to" in client.get("/home").get_data(as_text=True)
    client.post(f"/sessions/proposals/{proposal.id}/accept", data={"next": "home"})
    db.session.refresh(session)
    assert session.starts_at == new_start


def test_unverified_client_sees_confirm_email_note(app, db, tutor):  # noqa: F811
    unverified = make_user(db, email="new@example.com", role="student", verified=False)
    connections.connect_via_invite(connections.link_invite(tutor), unverified)
    book(unverified, tutor)
    browser = app.test_client()
    sign_in(browser, email="new@example.com")
    assert "Confirm your email to send" in browser.get("/home").get_data(as_text=True)


# --- Calendar -----------------------------------------------------------------------


def test_week_places_sessions_on_the_grid(db, tutor, student):  # noqa: F811
    session = book(student, tutor)
    local = utc_to_local(session.starts_at, student.timezone)
    data = calendar.week(student, local.date())
    placed = [p for p in data["placed"] if p.session.id == session.id][0]
    assert placed.column == local.weekday() + 2
    assert placed.span == 4  # 60 minutes / 15
    first_hour = data["hours"][0]
    assert placed.row == ((local.hour * 60 + local.minute) - first_hour * 60) // 15 + 2


def test_week_and_month_pages(client, db, tutor, student):  # noqa: F811
    session = book(student, tutor)
    local = utc_to_local(session.starts_at, student.timezone).date()
    sign_in(client, email="sam@example.com")
    week = client.get(f"/sessions/calendar?view=week&date={local.isoformat()}")
    month = client.get(f"/sessions/calendar?view=month&date={local.isoformat()}")
    assert week.status_code == month.status_code == 200
    assert b"Latin" in week.data and b"Latin" in month.data
    assert client.get("/sessions/calendar?view=week&date=not-a-date").status_code == 200


def test_month_grid_covers_whole_weeks(db, tutor):  # noqa: F811
    data = calendar.month(tutor, date(2026, 2, 10))
    assert data["weeks"][0][0].weekday() == 0
    assert all(len(week) == 7 for week in data["weeks"])
    assert date(2026, 2, 1) in data["weeks"][0] and date(2026, 2, 28) in data["weeks"][-1]


def test_month_shows_three_then_more(db, tutor, student):  # noqa: F811
    slots = booking.bookable_slots(tutor, 30)
    day = utc_to_local(slots[0].starts_at, tutor.timezone).date()
    same_day = [s for s in slots if utc_to_local(s.starts_at, tutor.timezone).date() == day]
    booked = 0
    for slot in same_day[::2][:4]:
        book(student, tutor, start=slot.starts_at, minutes=30)
        booked += 1
    data = calendar.month(student, day)
    assert len(data["by_day"][day]) == booked


def test_calendar_only_shows_your_own_sessions(app, db, tutor, student):  # noqa: F811
    session = book(student, tutor)
    local = utc_to_local(session.starts_at, student.timezone).date()
    make_user(db, email="eve@example.com", role="student")
    eve = app.test_client()
    sign_in(eve, email="eve@example.com")
    page = eve.get(f"/sessions/calendar?view=week&date={local.isoformat()}").get_data(as_text=True)
    assert "Latin" not in page


def test_cancelled_sessions_are_not_on_the_calendar(db, tutor, student):  # noqa: F811
    session = book(student, tutor)
    booking.cancel(session, student)
    local = utc_to_local(session.starts_at, student.timezone).date()
    assert calendar.week(student, local)["placed"] == []


def test_week_navigation_links(db, tutor):  # noqa: F811
    data = calendar.week(tutor, date(2026, 3, 11))
    assert data["days"][0] == date(2026, 3, 9)
    assert data["previous"] == date(2026, 3, 2) and data["next"] == date(2026, 3, 16)
    assert data["next"] - data["previous"] == timedelta(days=14)
