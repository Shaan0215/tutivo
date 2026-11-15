"""Motion (DESIGN.md §6): pages slide into each other, buttons press in, and
reduced-motion settings turn it all off. Other browser tests run with reduced
motion so their checks see final states; these run with real motion."""

from tests.browser.conftest import sign_in

# "pageswap" fires on the page being left. It carries a view transition when
# the browser starts one. (The new page can still skip it on a slow machine,
# which is the browser's rule, so the old page's side is what's checked.)
RECORD = """
window.addEventListener('pageswap', (e) => {
  sessionStorage.setItem('vt', e.viewTransition ? 'yes' : 'no');
});
"""


def _context(browser, **kwargs):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, **kwargs)
    context.add_init_script(RECORD)
    return context.new_page()


def test_moving_between_pages_animates_and_the_marker_follows(browser, live_server):
    page = _context(browser, motion=True)
    sign_in(page, live_server)
    page.goto(f"{live_server}/home")
    marker = page.locator(".sidebar .nav-indicator")
    assert marker.count() == 1
    assert marker.evaluate("e => getComputedStyle(e).viewTransitionName") == "nav-indicator"

    # A page change that starts while the last one is still sliding in skips
    # its animation (the browser's rule). People don't tap that fast; tests do.
    page.wait_for_timeout(700)
    page.click(".sidebar a.nav-item:has-text('Sessions')")
    page.wait_for_url("**/sessions**")
    assert page.evaluate("sessionStorage.getItem('vt')") == "yes"
    # The marker moved to the new page's item.
    assert "Sessions" in page.locator(".sidebar .nav-item:has(.nav-indicator)").inner_text()


def test_buttons_press_in(browser, live_server):
    page = _context(browser, motion=True)
    page.goto(f"{live_server}/auth/login")
    button = page.locator("button[type=submit]")
    box = button.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.wait_for_timeout(250)
    pressed = button.evaluate("e => getComputedStyle(e).transform")
    page.mouse.up()
    assert pressed not in ("none", "matrix(1, 0, 0, 1, 0, 0)"), pressed


def test_reduced_motion_turns_page_transitions_off(browser, live_server):
    page = _context(browser)  # reduced motion
    sign_in(page, live_server)
    page.goto(f"{live_server}/home")
    page.click(".sidebar a.nav-item:has-text('Sessions')")
    page.wait_for_url("**/sessions**")
    assert page.evaluate("sessionStorage.getItem('vt')") == "no"
