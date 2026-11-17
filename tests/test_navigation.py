"""The app's navigation: grouped sidebar, counts of what's waiting, slim footer (makeover A)."""

import re

from app import navigation
from app.services import messaging, safety
from app.services.home import requests_waiting_count
from tests.test_auth import sign_in
from tests.test_booking import book
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)


def _tutor_page(app, tutor, path="/home"):  # noqa: F811
    browser = app.test_client()
    sign_in(browser, email="tutor@example.com")
    return browser.get(path).get_data(as_text=True)


def _counts(page: str) -> list[str]:
    return re.findall(r'<span class="count nav-count">(\d+)</span>', page)


def test_nothing_waiting_shows_no_counts(app, db, tutor, student):  # noqa: F811
    page = _tutor_page(app, tutor)
    assert _counts(page) == []
    assert "nav-dot" not in page


def test_unread_messages_and_requests_are_counted(app, db, tutor, student):  # noqa: F811
    messaging.send(student, tutor, "One")
    messaging.send(student, tutor, "Two")
    book(student, tutor)
    page = _tutor_page(app, tutor)
    assert sorted(_counts(page)) == ["1", "2"]
    assert "> 2 new</span>" in page and "> 1 waiting</span>" in page


def test_reading_the_messages_clears_the_count(app, db, tutor, student):  # noqa: F811
    messaging.send(student, tutor, "Hello")
    messaging.mark_read(messaging.find_conversation(tutor.id, student.id), tutor)
    assert messaging.unread_count(tutor) == 0
    assert messaging.unread_count(student) == 0


def test_blocked_people_are_not_counted(app, db, tutor, student):  # noqa: F811
    messaging.send(student, tutor, "Hello")
    safety.block(tutor, student)
    assert messaging.unread_count(tutor) == 0


def test_held_requests_are_not_counted(app, db, tutor, student):  # noqa: F811
    book(student, tutor)
    assert requests_waiting_count(tutor) == 1
    student.email_verified_at = None
    db.session.commit()
    assert requests_waiting_count(tutor) == 0


def test_sidebar_has_three_groups(app, db, tutor):  # noqa: F811
    with app.test_request_context():
        items = [item for item in navigation.NAV_ITEMS if "tutor" in item.roles]
        groups = navigation.nav_groups(items)
    assert [[i.label for i in g] for g in groups] == [
        ["Home", "Sessions", "Messages"],
        ["Clients", "Open times", "Earnings"],
        ["Profile", "Settings"],
    ]


def test_phone_top_bar_shows_the_wordmark_not_the_title(app, db, tutor, student):  # noqa: F811
    page = _tutor_page(app, tutor, "/sessions")
    header = page[page.index("vt-topbar") : page.index("</header>")]
    assert 'class="wordmark"' in header and "Sessions" not in header


def test_app_footer_folds_the_legal_pages(app, db, tutor, student):  # noqa: F811
    page = _tutor_page(app, tutor)
    footer = page[page.index('<footer class="footer-compact') : page.index("</footer>")]
    assert "is run by" in footer and "Contact" in footer and "Send feedback" in footer
    assert "<summary" in footer and "Legal and policies" in footer
    assert footer.index("<summary") < footer.index("/privacy")
