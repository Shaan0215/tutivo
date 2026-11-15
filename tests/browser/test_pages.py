"""Every page: no accessibility violations, no browser errors, in light and dark."""

from datetime import date

import pytest

from tests.browser.conftest import run_axe, sign_in

PUBLIC_PAGES = [
    "/",
    "/terms",
    "/privacy",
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
    assert page.evaluate("document.documentElement.dataset.theme") is None


def test_dialog_opens_and_escape_closes(page, live_server):
    page.goto(live_server + "/dev/components")
    trigger = page.locator("[data-dialog-open='demo-dialog']")
    trigger.click()
    assert page.locator("#demo-dialog").is_visible()
    page.keyboard.press("Escape")
    assert not page.locator("#demo-dialog").is_visible()
    assert page.evaluate("document.activeElement.dataset.dialogOpen") == "demo-dialog"
