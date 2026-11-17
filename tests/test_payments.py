"""Phase 4g: manual payments, payment methods, earnings, and free mode."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Payment
from app.services import booking, payments
from app.services.email import outbox
from tests.test_auth import make_user, sign_in
from tests.test_booking import book, make_past_session
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)


@pytest.fixture
def done(db, tutor, student):  # noqa: F811
    """A completed $45 session with its payment."""
    session = make_past_session(db, tutor, student)
    booking.complete(session, tutor)
    return session


@pytest.fixture
def browsers(app, tutor, student):  # noqa: F811
    tutor_browser, student_browser = app.test_client(), app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    sign_in(student_browser, email="sam@example.com")
    return tutor_browser, student_browser


# --- Creating payments ------------------------------------------------------------


def test_completing_a_paid_session_creates_payment_due(db, done, student):  # noqa: F811
    payment = done.payment
    assert payment.status == "unpaid" and payment.amount_cents == done.price_cents == 4500
    assert payment.payer_id == student.id and payment.method == "manual"


def test_free_sessions_never_create_payments(db, tutor, student):  # noqa: F811
    tutor.tutor_profile.payment_mode = "free"
    session = make_past_session(db, tutor, student)
    session.price_cents = 0
    booking.complete(session, tutor)
    assert db.session.scalar(select(Payment)) is None


def test_completing_twice_does_not_double_charge(db, done):
    assert payments.create_for_completed(done) is done.payment
    assert len(db.session.scalars(select(Payment)).all()) == 1


def test_no_email_is_sent_automatically(db, tutor, student):  # noqa: F811
    session = make_past_session(db, tutor, student)
    outbox().clear()
    booking.complete(session, tutor)
    assert outbox() == []  # reminders only when the tutor asks (PLAN.md §2.2)


# --- The lifecycle ------------------------------------------------------------------


def test_client_reports_then_tutor_confirms(db, done, browsers):
    tutor_browser, student_browser = browsers
    payment = done.payment
    student_browser.post(f"/sessions/payments/{payment.id}/reported")
    db.session.refresh(payment)
    assert payment.status == "client_reported" and payment.reported_at
    assert "says they paid" in tutor_browser.get("/home").get_data(as_text=True)
    tutor_browser.post(f"/sessions/payments/{payment.id}/received", data={"next": "home"})
    db.session.refresh(payment)
    assert payment.status == "paid" and payment.confirmed_at


def test_tutor_can_confirm_cash_directly_and_undo(db, done, tutor):  # noqa: F811
    payment = done.payment
    payments.confirm_received(payment, tutor)
    assert payment.status == "paid"
    payments.mark_unpaid(payment, tutor)
    assert payment.status == "unpaid" and payment.confirmed_at is None


def test_waive(db, done, tutor):  # noqa: F811
    payments.waive(done.payment, tutor)
    assert done.payment.status == "waived"


def test_only_the_right_person_can_act(db, done, tutor, student):  # noqa: F811
    with pytest.raises(payments.PaymentError):
        payments.confirm_received(done.payment, student)
    with pytest.raises(payments.PaymentError):
        payments.report_paid(done.payment, tutor)
    with pytest.raises(payments.PaymentError):
        payments.waive(done.payment, student)


def test_strangers_get_404(app, db, done):
    make_user(db, email="eve@example.com", role="student")
    eve = app.test_client()
    sign_in(eve, email="eve@example.com")
    assert eve.post(f"/sessions/payments/{done.payment.id}/reported").status_code == 404


def test_reminder_once_a_day_with_pay_links(db, done, tutor):  # noqa: F811
    tutor.tutor_profile.payment_methods = [{"method": "venmo", "handle": "avery-demo"}]
    db.session.commit()
    outbox().clear()
    now = datetime(2026, 11, 20, 12, tzinfo=UTC)
    payments.send_reminder(done.payment, tutor, now=now)
    email = outbox()[-1]
    assert email.to == "sam@example.com" and "$45" in email.text
    assert "https://venmo.com/avery-demo?txn=pay&amount=45.00" in email.text
    with pytest.raises(payments.PaymentError, match="last day"):
        payments.send_reminder(done.payment, tutor, now=now + timedelta(hours=5))
    payments.send_reminder(done.payment, tutor, now=now + timedelta(hours=25))


# --- Payment methods -----------------------------------------------------------------


def test_pay_links_fill_in_the_amount(db, tutor):  # noqa: F811
    tutor.tutor_profile.payment_methods = [
        {"method": "venmo", "handle": "avery-demo"},
        {"method": "paypal", "handle": "averydemo"},
        {"method": "cashapp", "handle": "avery"},
        {"method": "zelle", "handle": "avery@example.com"},
        {"method": "other", "handle": "Cash at the session"},
    ]
    options = {o["key"]: o for o in payments.pay_options(tutor, 3375, "Latin")}
    assert options["venmo"]["link"].startswith("https://venmo.com/avery-demo?txn=pay&amount=33.75")
    assert options["paypal"]["link"] == "https://paypal.me/averydemo/33.75USD"
    assert options["cashapp"]["link"] == "https://cash.app/$avery/33.75"
    assert options["zelle"]["link"] is None and options["zelle"]["handle"] == "avery@example.com"
    assert options["other"]["link"] is None


@pytest.mark.parametrize(
    "key, value",
    [("venmo", "ab"), ("venmo", "has space"), ("zelle", "5555551234"), ("cashapp", "a" * 30)],
)
def test_bad_payment_handles_are_refused(key, value):
    saved, errors = payments.validate_methods({key: value})
    assert saved == [] and key in errors


def test_handles_are_cleaned():
    saved, errors = payments.validate_methods({"venmo": "@avery-demo", "cashapp": "$avery"})
    assert errors == {}
    assert saved == [
        {"method": "venmo", "handle": "avery-demo"},
        {"method": "cashapp", "handle": "avery"},
    ]


def test_methods_are_visible_only_to_connected_clients(app, db, done, tutor, browsers):  # noqa: F811
    tutor_browser, student_browser = browsers
    tutor_browser.post("/tutor/profile/payment-methods", data={"venmo": "avery-demo"})
    assert db.session.get(type(tutor.tutor_profile), tutor.id).payment_methods
    page = student_browser.get(f"/sessions/{done.id}").get_data(as_text=True)
    assert "Pay $45 with Venmo" in page
    public = app.test_client().get(f"/t/{tutor.tutor_profile.slug}").get_data(as_text=True)
    assert "avery-demo" not in public


# --- Fixed prices -----------------------------------------------------------------------


def test_fixed_prices_are_saved_used_and_shown(app, db, tutor, browsers):  # noqa: F811
    tutor_browser, _ = browsers
    tutor_browser.post(
        "/tutor/profile/payment",
        data={"payment_mode": "manual", "rate": "45", "price_30": "25", "price_60": "40"},
    )
    profile = db.session.get(type(tutor.tutor_profile), tutor.id)
    assert profile.fixed_prices == {"30": 2500, "60": 4000}
    assert booking.quote(tutor, 60)[0] == 4000 and booking.quote(tutor, 45)[0] == 3375
    public = app.test_client().get(f"/t/{profile.slug}").get_data(as_text=True)
    assert "30 minutes: $25" in public and "60 minutes: $40" in public


def test_bad_fixed_price_is_refused(db, tutor, browsers):  # noqa: F811
    tutor_browser, _ = browsers
    response = tutor_browser.post(
        "/tutor/profile/payment", data={"payment_mode": "manual", "rate": "45", "price_30": "abc"}
    )
    assert response.status_code == 400


# --- Balances and earnings --------------------------------------------------------------


def test_balance_per_client_on_clients_page(db, done, tutor, student, browsers):  # noqa: F811
    tutor_browser, _ = browsers
    assert payments.balance(tutor.id, student.id) == 4500
    # The amount owed is on the highlighter (makeover C).
    page = tutor_browser.get("/tutor/clients").get_data(as_text=True)
    assert 'Owes <span class="marker ml-1">$45.00</span>' in page
    payments.confirm_received(done.payment, tutor)
    assert payments.balance(tutor.id, student.id) == 0


def test_earnings_by_period(db, tutor, student):  # noqa: F811
    now = datetime.now(UTC)
    paid = make_past_session(db, tutor, student)
    booking.complete(paid, tutor)
    payments.confirm_received(paid.payment, tutor)
    old = make_past_session(db, tutor, student)
    old.starts_at -= timedelta(days=400)
    old.ends_at -= timedelta(days=400)
    db.session.commit()
    booking.complete(old, tutor)
    totals = payments.earnings(tutor, now=now)
    assert totals["week"] == {"collected": 4500, "outstanding": 0}
    assert totals["all"] == {"collected": 4500, "outstanding": 4500}
    assert totals["year"]["outstanding"] == 0


def test_earnings_page_and_home_summary(db, done, browsers):
    tutor_browser, _ = browsers
    page = tutor_browser.get("/tutor/earnings").get_data(as_text=True)
    assert "This week" in page and "$45.00 still due" in page and "Still due" in page
    assert "This month" in tutor_browser.get("/home").get_data(as_text=True)


def test_client_sees_payment_due(db, done, browsers):
    _, student_browser = browsers
    assert "Payment due" in student_browser.get("/home").get_data(as_text=True)
    assert "I&#39;ve paid" in student_browser.get("/my/payments").get_data(as_text=True)


# --- Free mode: no money anywhere --------------------------------------------------------


def test_free_mode_shows_hours_and_no_currency_anywhere(app, db, tutor, student):  # noqa: F811
    """PLAN.md 4g done-when: free-mode pages show no currency symbols."""
    profile = tutor.tutor_profile
    profile.payment_mode = "free"
    profile.setup_completed_at = profile.created_at
    db.session.commit()
    upcoming = book(student, tutor)
    booking.confirm(upcoming, tutor)
    past = make_past_session(db, tutor, student)
    past.price_cents = 0
    db.session.commit()
    booking.complete(past, tutor)

    tutor_browser, student_browser = app.test_client(), app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    sign_in(student_browser, email="sam@example.com")
    earnings = tutor_browser.get("/tutor/earnings").get_data(as_text=True)
    assert "Hours" in earnings and "1 hour" in earnings
    tutor_pages = ["/home", "/tutor/earnings", "/tutor/clients", "/tutor/profile", "/sessions"]
    tutor_pages += [f"/sessions/{upcoming.id}", f"/sessions/{past.id}", "/sessions/calendar"]
    student_pages = ["/home", "/my/tutors", "/my/payments", "/sessions", f"/sessions/{past.id}"]
    student_pages += [f"/sessions/book/{tutor.id}", f"/t/{profile.slug}"]
    for browser, pages in ((tutor_browser, tutor_pages), (student_browser, student_pages)):
        for path in pages:
            page = browser.get(path, follow_redirects=True).get_data(as_text=True)
            visible = page.split("<body", 1)[1]
            assert "$" not in visible, f"{path} shows a currency symbol"
