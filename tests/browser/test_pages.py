"""Every page: no accessibility violations, no browser errors, in light and dark."""

from datetime import date

import pytest
from playwright.sync_api import expect

from tests.browser.conftest import run_axe, sign_in

PUBLIC_PAGES = [
    "/",
    "/terms",
    "/privacy",
    "/refunds",
    "/guidelines",
    "/accessibility",
    "/about",
    "/contact",
    "/auth/signup",
    "/auth/login",
    "/auth/forgot",
    "/auth/check-email",
    "/no-such-page",
    "/dev/components",
]


def check(page):
    page.wait_for_load_state("networkidle")
    violations = run_axe(page)
    assert violations == [], violations
    assert page.problems == [], page.problems
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


@pytest.mark.parametrize("path", PUBLIC_PAGES)
def test_public_page(page, live_server, path):
    page.goto(live_server + path)
    check(page)


def test_signup_details_page(page, live_server):
    page.goto(live_server + "/auth/signup")
    page.check("text=Student")
    page.select_option("#birth_month", "3")
    page.select_option("#birth_year", str(date.today().year - 16))
    page.click("button:has-text('Next')")
    page.wait_for_url("**/auth/signup/details")
    check(page)
    # The browser filled in its time zone for the hidden field.
    assert page.input_value('input[name="timezone"]') != ""


def test_signup_errors_page(page, live_server):
    page.goto(live_server + "/auth/signup")
    page.click("button:has-text('Next')")
    assert page.locator(".field-error").count() >= 1
    check(page)


def test_settings_page(page, live_server):
    sign_in(page, live_server)
    check(page)


def test_settings_on_desktop(page, live_server):
    page.set_viewport_size({"width": 1440, "height": 900})
    sign_in(page, live_server)
    assert page.locator("aside .nav-item[aria-current=page]").is_visible()
    check(page)


def test_theme_choice_applies_and_persists(page, live_server):
    sign_in(page, live_server)
    page.click("label[for='theme-dark']")
    page.wait_for_load_state("networkidle")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.reload()
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.click("label[for='theme-system']")
    page.wait_for_load_state("networkidle")
    assert page.evaluate("document.documentElement.dataset.theme") == "system"
    page.click("label[for='theme-light']")
    page.wait_for_load_state("networkidle")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"


def test_dialog_opens_and_escape_closes(page, live_server):
    page.goto(live_server + "/dev/components")
    trigger = page.locator("[data-dialog-open='demo-dialog']")
    trigger.click()
    assert page.locator("#demo-dialog").is_visible()
    page.keyboard.press("Escape")
    # Closing animates (one frame with reduced motion), so wait for it.
    expect(page.locator("#demo-dialog")).to_be_hidden(timeout=2000)
    assert page.evaluate("document.activeElement.dataset.dialogOpen") == "demo-dialog"


@pytest.mark.parametrize("step", ["subjects", "where", "payment", "profile"])
def test_setup_steps(page, live_server, step):
    sign_in(page, live_server)
    page.goto(f"{live_server}/tutor/setup/{step}")
    check(page)


def test_tutor_profile_pages(page, live_server):
    sign_in(page, live_server)
    page.goto(f"{live_server}/tutor/profile")
    check(page)
    page.goto(f"{live_server}/t/avery-d")
    check(page)


def test_rate_box_appears_only_for_manual_payments(page, live_server):
    sign_in(page, live_server)
    page.goto(f"{live_server}/tutor/setup/payment")
    assert not page.locator("#rate").is_visible()
    page.check("input[value='manual']")
    assert page.locator("#rate").is_visible()


def test_setup_end_to_end_is_quick(browser, live_server):
    """The 4a target is under 3 minutes for a person. The scripted path is 5 taps.
    Runs once (it finishes setup for the shared test tutor)."""
    import time

    page = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
    sign_in(page, live_server)
    start = time.monotonic()
    page.goto(f"{live_server}/tutor/setup/subjects")
    page.fill("#subjects-0", "Latin")
    page.click("button:has-text('Next')")
    page.click("button:has-text('Next')")
    page.check("input[value='free']")
    page.click("button:has-text('Next')")
    page.click("button:has-text('Finish')")
    page.wait_for_url("**/tutor/profile")
    assert time.monotonic() - start < 10
    assert page.locator("#profile-link").input_value().endswith("/t/avery-d")


def test_tutor_clients_page(page, live_server):
    sign_in(page, live_server)
    page.goto(f"{live_server}/tutor/clients")
    check(page)


@pytest.mark.parametrize("path", ["/my/tutors", "/my/find", "/my/find?subject=latin", "REQUEST"])
def test_student_pages(page, live_server, live_app, path):
    sign_in(page, live_server, email="sam@example.com")
    if path == "REQUEST":
        path = f"/my/request/{live_app.config['BROWSER_TUTOR_ID']}"
    page.goto(live_server + path)
    check(page)


def test_parent_learners_page(page, live_server):
    sign_in(page, live_server, email="pat@example.com")
    page.goto(f"{live_server}/my/learners")
    check(page)


def test_invite_pages(page, live_server, live_app):
    page.goto(live_server + live_app.config["BROWSER_INVITE_PATH"])
    check(page)
    page.goto(f"{live_server}/i/not-a-real-token")
    check(page)


def test_open_times_page(page, live_server):
    sign_in(page, live_server)
    page.goto(f"{live_server}/tutor/open-times")
    check(page)


def test_custom_week_is_quick(browser, live_server):
    """Target: a normal week in under 2 minutes. Scripted: 4 day taps, 2 times, 1 tap."""
    import time

    page = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
    sign_in(page, live_server)
    start = time.monotonic()
    page.goto(f"{live_server}/tutor/open-times")
    for day in ("Mon", "Tue", "Wed", "Thu"):
        page.click(f".day-toggle:has-text('{day}')")
    page.fill("#start", "4pm")
    page.fill("#end", "7pm")
    page.click("button:has-text('Add hours')")
    page.wait_for_load_state("networkidle")
    assert time.monotonic() - start < 10
    assert page.locator("text=4:00 PM to 7:00 PM").count() == 4
    check_page = page  # the page with hours listed also passes the checks
    check_page.problems = []
    assert run_axe(check_page) == []


def test_booking_end_to_end(browser, live_server):
    """PLAN.md 4d done-when: the booking flow passes a browser test (3 taps)."""
    student = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
    student.problems = []
    sign_in(student, live_server, email="sam@example.com")
    student.goto(f"{live_server}/my/tutors")
    student.click("a[aria-label^='Book a session']")  # tap 1
    student.wait_for_url("**/sessions/book/**")
    assert run_axe(student) == []
    student.locator("section a.btn").first.click()  # tap 2: a time
    student.wait_for_url("**/review**")
    assert run_axe(student) == []
    # (Prices are tested in tests/test_booking.py; an earlier browser test puts
    # this shared demo tutor in free mode.)
    student.click("button:has-text('Request session')")  # tap 3
    student.wait_for_url("**/sessions/*")
    assert "Pending" in student.content()
    assert run_axe(student) == []
    session_url = student.url

    tutor = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    sign_in(tutor, live_server)
    tutor.goto(session_url)
    tutor.click("button:has-text('Confirm')")
    tutor.wait_for_load_state("networkidle")
    assert "Confirmed" in tutor.content()
    assert run_axe(tutor) == []

    student.goto(f"{live_server}/sessions")
    assert "Confirmed" in student.content()
    assert run_axe(student) == []


@pytest.mark.parametrize("who", ["avery@example.com", "sam@example.com"])
def test_sessions_list_page(page, live_server, who):
    sign_in(page, live_server, email=who)
    page.goto(f"{live_server}/sessions")
    check(page)


@pytest.mark.parametrize("who", ["avery@example.com", "sam@example.com", "pat@example.com"])
def test_home_pages(page, live_server, who):
    sign_in(page, live_server, email=who)
    page.goto(f"{live_server}/home")
    check(page)


@pytest.mark.parametrize("view", ["week", "month"])
@pytest.mark.parametrize("width", [390, 1440])
def test_calendar_pages(page, live_server, view, width):
    page.set_viewport_size({"width": width, "height": 900})
    sign_in(page, live_server, email="sam@example.com")
    page.goto(f"{live_server}/sessions/calendar?view={view}")
    check(page)


def test_one_tap_confirm_from_home(browser, live_server):
    """PLAN.md 4e done-when: a tutor confirms a request in one tap from the dashboard."""
    student = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
    sign_in(student, live_server, email="sam@example.com")
    student.goto(f"{live_server}/home")
    student.click("a[aria-label^='Book a session']")
    student.locator("section a.btn").nth(3).click()
    student.click("button:has-text('Request session'), button:has-text('Book session')")
    student.wait_for_url("**/sessions/*")

    tutor = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
    sign_in(tutor, live_server)
    tutor.goto(f"{live_server}/home")
    confirms = tutor.locator("button:has-text('Confirm')")
    before = confirms.count()
    assert before >= 1
    confirms.first.click()  # the one tap
    tutor.wait_for_url(f"{live_server}/home")
    assert tutor.locator("button:has-text('Confirm')").count() == before - 1


def test_messages_live_between_two_browsers(browser, live_server, live_app):
    """PLAN.md 4f done-when: two browsers exchange messages without a refresh,
    and none are skipped, even several sent in the same second."""
    import time

    from app.extensions import db
    from app.models import User
    from app.services import messaging

    tutor_id = live_app.config["BROWSER_TUTOR_ID"]
    student_id = live_app.config["BROWSER_STUDENT_ID"]
    tutor = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    student = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
    tutor.problems, student.problems = [], []
    sign_in(tutor, live_server)
    sign_in(student, live_server, email="sam@example.com")
    tutor.goto(f"{live_server}/messages/with/{student_id}")
    student.goto(f"{live_server}/messages/with/{tutor_id}")

    for text in ("First", "Second", "Third"):
        student.fill("#body", text)
        student.click("#send-form button[type=submit]")
        student.wait_for_selector(f"#thread li:has-text('{text}')")

    # Several more in the same second, straight from the server.
    with live_app.app_context():
        sender = db.session.get(User, student_id)
        recipient = db.session.get(User, tutor_id)
        for i in range(5):
            messaging.send(sender, recipient, f"Burst {i}")

    deadline = time.monotonic() + 10
    expected = ["First", "Second", "Third"] + [f"Burst {i}" for i in range(5)]
    while time.monotonic() < deadline:
        bodies = tutor.locator("#thread .message-body").all_inner_texts()
        if bodies[-len(expected) :] == expected:
            break
        tutor.wait_for_timeout(500)
    assert tutor.locator("#thread .message-body").all_inner_texts()[-len(expected) :] == expected
    assert tutor.url.endswith(f"/messages/with/{student_id}")  # never reloaded

    tutor.fill("#body", "Got them all")
    tutor.click("#send-form button[type=submit]")
    student.wait_for_selector("#thread li:has-text('Got them all')", timeout=10000)
    for page_ in (tutor, student):
        assert run_axe(page_) == []
    assert tutor.problems == [] and student.problems == []


@pytest.mark.parametrize("who", ["avery@example.com", "sam@example.com"])
def test_messages_list_and_report_pages(page, live_server, live_app, who):
    sign_in(page, live_server, email=who)
    page.goto(f"{live_server}/messages")
    check(page)
    page.goto(f"{live_server}/account/report/user/{live_app.config['BROWSER_TUTOR_ID']}")
    if who == "sam@example.com":
        check(page)


def test_earnings_and_payments_pages(page, live_server):
    sign_in(page, live_server)
    page.goto(f"{live_server}/tutor/earnings")
    check(page)


def test_client_payments_page(page, live_server):
    sign_in(page, live_server, email="sam@example.com")
    page.goto(f"{live_server}/my/payments")
    check(page)


def test_paid_session_flow_in_browser(browser, live_server, live_app):
    """Complete a session as the tutor, then the student sees Payment due and pays."""
    from datetime import timedelta

    from app.extensions import db
    from app.models import TutoringSession, User
    from app.utils.timeutil import utcnow

    with live_app.app_context():
        tutor_user = db.session.get(User, live_app.config["BROWSER_TUTOR_ID"])
        tutor_user.tutor_profile.payment_mode = "manual"
        tutor_user.tutor_profile.rate_cents = 4500
        tutor_user.tutor_profile.payment_methods = [{"method": "venmo", "handle": "avery-demo"}]
        start = utcnow() - timedelta(minutes=30)
        session = TutoringSession(
            tutor_id=tutor_user.id,
            client_id=live_app.config["BROWSER_STUDENT_ID"],
            subject="Latin",
            starts_at=start,
            ends_at=start + timedelta(hours=1),
            status="confirmed",
            requested_by=live_app.config["BROWSER_STUDENT_ID"],
            mode="online",
            price_cents=4500,
            rate_cents_snapshot=4500,
        )
        db.session.add(session)
        db.session.commit()
        session_id = session.id

    tutor = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
    sign_in(tutor, live_server)
    tutor.goto(f"{live_server}/sessions/{session_id}")
    tutor.click("button:has-text('Mark completed')")
    tutor.wait_for_load_state("networkidle")
    assert "Payment due" in tutor.content()
    assert run_axe(tutor) == []

    student = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
    sign_in(student, live_server, email="sam@example.com")
    student.goto(f"{live_server}/sessions/{session_id}")
    assert student.locator("a:has-text('Pay $45 with Venmo')").count() == 1
    assert run_axe(student) == []
    student.click("button:has-text('I’ve paid'), button:has-text(\"I've paid\")")
    student.wait_for_load_state("networkidle")
    assert "Waiting for Avery to confirm" in student.content()

    tutor.goto(f"{live_server}/home")
    tutor.click("button:has-text('Received')")
    tutor.wait_for_load_state("networkidle")
    tutor.goto(f"{live_server}/sessions/{session_id}")
    assert ">Paid<" in tutor.content().replace("\n", "").replace("  ", "")


@pytest.mark.parametrize("path", ["/cookies", "/feedback"])
def test_cookie_and_feedback_pages(page, live_server, path):
    page.goto(live_server + path)
    check(page)


def test_delete_account_page(page, live_server):
    sign_in(page, live_server, email="pat@example.com")
    page.goto(f"{live_server}/account/delete")
    check(page)


def test_cookie_notice_shows_once(browser, live_server):
    page = browser.new_context(show_cookie_notice=True).new_page()
    page.goto(live_server + "/")
    notice = page.locator("#cookie-notice")
    assert notice.is_visible()
    assert run_axe(page) == []
    page.click("[data-dismiss-cookie-notice]")
    assert not notice.is_visible()
    page.reload()
    assert not page.locator("#cookie-notice").is_visible()


@pytest.mark.parametrize(
    "path",
    [
        "/admin",
        "/admin/reports",
        "REPORT",
        "/admin/users?q=sam",
        "/admin/metrics",
        "/admin/feedback",
        "/admin/deletions",
    ],
)
def test_admin_pages(page, live_server, live_app, path):
    sign_in(page, live_server, email="operator@example.com")
    if path == "REPORT":
        path = f"/admin/reports/{live_app.config['BROWSER_REPORT_ID']}"
    page.goto(live_server + path)
    check(page)


# --- Phase 7: the pages no other test visits -------------------------------------------------

REMAINING_PAGES = [
    ("avery@example.com", "/account"),
    ("sam@example.com", "/account"),
    ("avery@example.com", "/tutor/clients/{BROWSER_CONNECTION_ID}"),
    ("avery@example.com", "/sessions/{BROWSER_SESSION_ID}/reschedule"),
    ("sam@example.com", "/sessions/book/{BROWSER_TUTOR_ID}"),
    ("pat@example.com", "/my/learners/{BROWSER_LEARNER_ID}"),
    ("operator@example.com", "/admin/users/{BROWSER_STUDENT_ID}"),
    ("leaving@example.com", "/account/deletion"),
    (None, "{BROWSER_RESET_PATH}"),
]


@pytest.mark.parametrize("who, path", REMAINING_PAGES)
def test_remaining_pages(page, live_app, live_server, who, path):
    if who:
        sign_in(page, live_server, email=who)
    page.goto(live_server + path.format(**live_app.config))
    assert page.locator("h1").count() == 1
    check(page)


# --- Phase 7: every main page at every width (DESIGN.md breakpoints) ------------------------------

WIDTHS = [360, 390, 768, 1024, 1440]
RESPONSIVE_PAGES = [
    (None, "/"),
    (None, "/auth/signup"),
    (None, "/privacy"),
    (None, "/t/avery-d"),
    ("avery@example.com", "/home"),
    ("avery@example.com", "/sessions"),
    ("avery@example.com", "/sessions/calendar?view=week"),
    ("avery@example.com", "/sessions/{BROWSER_SESSION_ID}"),
    ("avery@example.com", "/tutor/open-times"),
    ("avery@example.com", "/tutor/earnings"),
    ("avery@example.com", "/messages/with/{BROWSER_STUDENT_ID}"),
    ("sam@example.com", "/my/tutors"),
    ("sam@example.com", "/sessions/book/{BROWSER_TUTOR_ID}"),
    ("operator@example.com", "/admin/metrics"),
]


@pytest.mark.parametrize("width", WIDTHS)
def test_no_sideways_scrolling_at_any_width(browser, live_app, live_server, width):
    """Layout doesn't depend on the theme, so one theme is enough here; axe
    runs in both themes in the tests above."""
    tab = browser.new_context(viewport={"width": width, "height": 900}).new_page()
    signed_in_as = "nobody"
    for who, path in RESPONSIVE_PAGES:
        if who and who != signed_in_as:
            tab.context.clear_cookies()
            sign_in(tab, live_server, email=who)
            signed_in_as = who
        elif not who and signed_in_as != "nobody":
            tab.context.clear_cookies()
            signed_in_as = "nobody"
        tab.goto(live_server + path.format(**live_app.config))
        tab.wait_for_load_state("networkidle")
        wide = tab.evaluate(
            """() => [...document.querySelectorAll('body *')]
                .filter(e => e.getBoundingClientRect().right > window.innerWidth + 1
                             && !e.closest('.overflow-x-auto, .table-scroll, [data-scroll-x]'))
                .slice(0, 3).map(e => e.tagName + '.' + e.className)"""
        )
        overflow = tab.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        assert not overflow, (width, path, wide)
    tab.context.close()
