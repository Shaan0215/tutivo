"""Make the product screenshots on the landing page (DESIGN.md §6 and §10).

    .venv/bin/python scripts/landing_shots.py

Uses the same throwaway demo app as scripts/screenshots.py (demo people named
"Demo", nothing real), takes phone-size pictures of real screens in light and
dark, and saves them as WebP in app/static/img/landing/. Run it again after a
screen changes so the landing page never shows an old design.
"""

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.screenshots import PASSWORD, start_server  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "app" / "static" / "img" / "landing"
VIEWPORT = {"width": 390, "height": 780}

# name, who is signed in, page, and a heading to scroll to the top (or None)
SHOTS = [
    ("dashboard", "avery@example.com", "/home", None),
    ("invite", "avery@example.com", "/tutor/clients", None),
    ("booking", "sam@example.com", "/sessions/book/{tutor}", None),
    ("summary", "sam@example.com", "/home", None),
    ("earnings", "avery@example.com", "/tutor/earnings", None),
]


def main() -> int:
    import logging

    from PIL import Image
    from playwright.sync_api import sync_playwright

    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    base, app = start_server()
    with app.app_context():
        from app.extensions import db
        from app.models import TutoringSession

        past = db.session.get(TutoringSession, app.config["SCREENSHOT_SESSION_ID"])
        past.summary = (
            "We worked through the ablative absolute in the passage from class. "
            "Next time: practice sentences 4 to 10."
        )
        # A tutor's real working day: setup done, one request waiting, one
        # session coming up. (No photo: Tutivo never uses stock or AI images.)
        from app.models import User
        from app.services import booking

        tutor = db.session.get(User, app.config["SCREENSHOT_TUTOR_ID"])
        student = db.session.get(User, app.config["SCREENSHOT_STUDENT_ID"])
        tutor.tutor_profile.headline = "AP Latin and middle school Spanish"
        tutor.tutor_profile.setup_steps = ["subjects", "where", "payment", "profile"]
        db.session.commit()
        slots = booking.bookable_slots(tutor, 60)
        upcoming = booking.request_session(
            student, tutor, start=slots[1].starts_at, minutes=60, subject="Latin", mode="online"
        )
        booking.confirm(upcoming, tutor)
        booking.request_session(
            student, tutor, start=slots[8].starts_at, minutes=60, subject="Latin", mode="online"
        )
    ids = {
        "tutor": app.config["SCREENSHOT_TUTOR_ID"],
        "session": app.config["SCREENSHOT_SESSION_ID"],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for theme in ("light", "dark"):
            for who in ("avery@example.com", "sam@example.com"):
                context = browser.new_context(
                    color_scheme=theme, viewport=VIEWPORT, device_scale_factor=2
                )
                context.add_init_script(
                    "try { localStorage.setItem('cookie_notice_seen', '1') } catch (e) {}"
                )
                page = context.new_page()
                page.goto(f"{base}/auth/login")
                page.fill("#email", who)
                page.fill("#password", PASSWORD)
                page.click("button:has-text('Sign in')")
                page.wait_for_load_state("networkidle")
                for name, person, path, heading in SHOTS:
                    if person != who:
                        continue
                    page.goto(base + path.format(**ids))
                    page.wait_for_load_state("networkidle")
                    if heading:
                        page.evaluate(
                            """(text) => {
                                const h = [...document.querySelectorAll('h2')]
                                    .find(e => e.textContent.trim() === text);
                                window.scrollTo(0, h.closest('section, .card').offsetTop - 72);
                            }""",
                            heading,
                        )
                    # The local test address would look broken. Until the real domain
                    # exists, show an obviously made-up one.
                    page.evaluate(
                        """(base) => document.querySelectorAll('input').forEach(i => {
                            if (i.value.startsWith(base)) {
                                i.value = 'https://tutivo.example' + i.value.slice(base.length);
                            }
                        })""",
                        base,
                    )
                    picture = Image.open(io.BytesIO(page.screenshot()))
                    target = OUT / f"{name}-{theme}.webp"
                    picture.save(target, "WEBP", quality=72, method=6)
                    print(target, f"{target.stat().st_size // 1024} KB")
                context.close()
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
