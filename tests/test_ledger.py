"""Makeover stage C: Earnings and Payments as ledgers, people lists, and the invite chip."""

from datetime import timedelta

from app.models import TutoringSession
from app.services import booking, messaging
from app.utils.timeutil import utcnow
from tests.test_auth import sign_in
from tests.test_booking import book, make_past_session
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)


def _page(app, email, path):
    browser = app.test_client()
    sign_in(browser, email=email)
    return browser.get(path).get_data(as_text=True)


def test_earnings_has_one_lead_figure_and_rows(app, db, tutor, student):  # noqa: F811
    page = _page(app, "tutor@example.com", "/tutor/earnings")
    assert page.count("lead-figure") == 1 and "Collected this month" in page
    assert "stat-value" not in page
    for label in ("This week", "This year", "All time"):
        assert label in page
    # Nothing due: no highlighter in the content.
    assert 'class="marker"' not in page


def test_money_due_is_on_the_highlighter(app, db, tutor, student):  # noqa: F811
    past = make_past_session(db, tutor, student)
    booking.complete(past, tutor)
    page = _page(app, "tutor@example.com", "/tutor/earnings")
    assert '<span class="marker">$45.00</span> still due' in page
    assert '<progress class="meter' in page
    # The client sees what they owe on the highlighter too.
    page = _page(app, "sam@example.com", "/my/payments")
    assert '<span class="marker">$45.00</span>' in page


def test_people_lists_show_the_next_session(app, db, tutor, student):  # noqa: F811
    session = book(student, tutor)
    booking.confirm(session, tutor)
    assert booking.next_session_times(tutor) == {student.id: session.starts_at}
    assert booking.next_session_times(student) == {tutor.id: session.starts_at}
    assert "Next: " in _page(app, "tutor@example.com", "/tutor/clients")
    assert "Next: " in _page(app, "sam@example.com", "/my/tutors")


def test_next_session_ignores_past_and_unconfirmed(db, tutor, student):  # noqa: F811
    book(student, tutor)  # requested, not confirmed
    start = utcnow() - timedelta(days=1)
    db.session.add(
        TutoringSession(
            tutor_id=tutor.id,
            client_id=student.id,
            subject="Latin",
            starts_at=start,
            ends_at=start + timedelta(hours=1),
            status="confirmed",
            requested_by=student.id,
            mode="online",
            price_cents=0,
        )
    )
    db.session.commit()
    assert booking.next_session_times(tutor) == {}


def test_unread_threads_show_a_count(app, db, tutor, student):  # noqa: F811
    messaging.send(student, tutor, "Hello")
    page = _page(app, "tutor@example.com", "/messages")
    assert '<span class="count">1</span><span class="sr-only"> new</span>' in page
    assert "status-dot bg-accent" not in page


def test_invite_chip_copies_the_full_address(app, db, tutor):  # noqa: F811
    page = _page(app, "tutor@example.com", "/tutor/clients")
    assert 'class="invite-chip"' in page
    assert 'data-copy-value="http://localhost/i/' in page
    assert 'value="localhost/i/' in page
