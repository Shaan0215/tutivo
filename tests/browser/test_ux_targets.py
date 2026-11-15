"""Phase 7: DESIGN.md §11.1 targets, re-measured with real clicks.

Each test does a core task in the browser and counts every tap (a click on a
button, link, checkbox, or choice). Typing in a box isn't a tap. The results
are recorded in docs/UX_TESTS.md. Times measured here are machine times; how
long a person takes is measured in the hallway tests.
"""

import re
from datetime import date, timedelta

from tests.browser.conftest import PASSWORD, sign_in


class Taps:
    def __init__(self, page):
        self.page, self.count = page, 0

    def click(self, selector):
        self.page.click(selector)
        self.count += 1

    def check(self, selector):
        self.page.check(selector)
        self.count += 1


def _new_user(live_app, email, role, years):
    from app.extensions import db
    from app.models import User
    from app.utils.timeutil import utcnow

    with live_app.app_context():
        user = User(
            email=email,
            role=role,
            first_name="New",
            last_name="Person",
            timezone="America/New_York",
            birth_month=1,
            birth_year=date.today().year - years,
            email_verified_at=utcnow(),
        )
        user.set_password(PASSWORD)
        db.session.add(user)
        db.session.commit()
        return user.id


def test_invite_link_to_booking_screen(browser, live_app, live_server):
    """Target: under 60 seconds. Taps from opening the link to the booking screen."""
    from app.services.email import outbox

    page = browser.new_context(viewport={"width": 390, "height": 844}, motion=True).new_page()
    taps = Taps(page)
    page.goto(live_server + live_app.config["BROWSER_INVITE_PATH"])
    taps.click("text=Sign up to connect")
    taps.check("text=Student")
    page.select_option("#birth_month", "3")
    taps.count += 1
    page.select_option("#birth_year", str(date.today().year - 16))
    taps.count += 1
    taps.click("button:has-text('Next')")
    page.fill("#first_name", "Jo")
    page.fill("#last_name", "Lee")
    page.fill("#email", "jo.ux@example.com")
    page.fill("#password", PASSWORD)
    taps.check("#agree")
    taps.click("button:has-text('Create account')")
    page.wait_for_url("**/check-email")
    assert "Avery" in page.content()  # already connected
    with live_app.app_context():
        link = re.search(r"https?://\S+/auth/verify/\S+", outbox()[-1].text).group(0)
    page.goto(live_server + link[link.index("/auth/verify/") :])  # tap the email link
    taps.count += 1
    taps.click("a[aria-label^='Book a session']")
    page.wait_for_url("**/sessions/book/**")
    assert taps.count == 9, taps.count  # 7 to sign up, 1 email link, 1 Book


def test_book_from_home_in_three_taps(browser, live_server):
    """Target: 4 taps or fewer from the home screen."""
    page = browser.new_context(viewport={"width": 390, "height": 844}, motion=True).new_page()
    sign_in(page, live_server, email="sam@example.com")
    taps = Taps(page)
    page.goto(f"{live_server}/home")
    taps.click("a[aria-label^='Book a session']")
    taps.click("section a.btn >> nth=0")
    page.wait_for_url("**/review**")
    taps.click("button:has-text('Request session'), button:has-text('Book session')")
    page.wait_for_url("**/sessions/*")
    assert taps.count <= 4, taps.count


def test_tutor_sets_a_normal_week_in_one_tap(browser, live_app, live_server):
    """Target: under 2 minutes. A quick start is one tap."""
    _new_user(live_app, "fresh.tutor@example.com", "tutor", 30)
    page = browser.new_context(viewport={"width": 390, "height": 844}, motion=True).new_page()
    sign_in(page, live_server, email="fresh.tutor@example.com")
    page.goto(f"{live_server}/tutor/open-times")
    taps = Taps(page)
    taps.click("text=Weekdays after school")
    page.wait_for_load_state("networkidle")
    assert "Remove" in page.content()
    assert taps.count == 1


def test_tutor_confirms_and_completes_in_one_tap_each(browser, live_app, live_server):
    """Targets: confirm a request in 1 tap from the dashboard; mark completed in 1 tap."""
    from app.extensions import db
    from app.models import TutoringSession, User
    from app.services import booking
    from app.utils.timeutil import utcnow

    with live_app.app_context():
        tutor = db.session.scalar(db.select(User).filter_by(email="avery@example.com"))
        student = db.session.scalar(db.select(User).filter_by(email="sam@example.com"))
        slot = booking.bookable_slots(tutor, 60)[9].starts_at
        booking.request_session(
            student, tutor, start=slot, minutes=60, subject="Latin", mode="online"
        )
        start = utcnow() - timedelta(minutes=90)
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

    page = browser.new_context(viewport={"width": 390, "height": 844}, motion=True).new_page()
    sign_in(page, live_server)
    page.goto(f"{live_server}/home")
    confirms = page.locator("button:has-text('Confirm')").count()
    taps = Taps(page)
    taps.click("button:has-text('Confirm') >> nth=0")
    page.wait_for_load_state("networkidle")
    assert page.locator("button:has-text('Confirm')").count() == confirms - 1
    assert taps.count == 1

    page.goto(f"{live_server}/home")
    completes = page.locator("button:has-text('Mark completed')").count()
    taps = Taps(page)
    taps.click("button:has-text('Mark completed') >> nth=0")
    page.wait_for_load_state("networkidle")
    page.goto(f"{live_server}/home")
    assert page.locator("button:has-text('Mark completed')").count() == completes - 1
    assert taps.count == 1


# --- Keyboard only (PLAN.md Phase 7 accessibility) ----------------------------------------------


def _tab_to(page, selector, text="", limit=80):
    """Press Tab until the focused element matches, like a keyboard user would."""
    for _ in range(limit):
        page.keyboard.press("Tab")
        if page.evaluate(
            "([s, t]) => document.activeElement.matches(s)"
            " && document.activeElement.textContent.includes(t)",
            [selector, text],
        ):
            ring = page.evaluate(
                """() => { const s = getComputedStyle(document.activeElement);
                           return s.outlineStyle !== 'none' && s.outlineWidth !== '0px'
                                  || s.boxShadow !== 'none'; }"""
            )
            assert ring, f"no visible focus ring on {selector}"
            return
    raise AssertionError(f"couldn't reach {selector} with Tab")


def test_book_a_session_with_only_the_keyboard(browser, live_server):
    page = browser.new_context(viewport={"width": 1440, "height": 900}, motion=True).new_page()
    page.goto(f"{live_server}/auth/login")
    _tab_to(page, "#email")
    page.keyboard.type("sam@example.com")
    _tab_to(page, "#password")
    page.keyboard.type(PASSWORD)
    _tab_to(page, "button[type=submit]")
    page.keyboard.press("Enter")
    page.wait_for_url("**/home")

    # The skip link comes first, so keyboard users can jump past the menu.
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.getAttribute('href')") == "#content"

    _tab_to(page, "a[aria-label^='Book a session']")
    page.keyboard.press("Enter")
    page.wait_for_url("**/sessions/book/**")
    _tab_to(page, "main section a.btn")
    page.keyboard.press("Enter")
    page.wait_for_url("**/review**")
    _tab_to(page, "button[type=submit]", text="session")
    page.keyboard.press("Enter")
    page.wait_for_url("**/sessions/*")
    assert "Pending" in page.content() or "Confirmed" in page.content()
