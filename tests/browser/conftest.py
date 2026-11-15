"""Browser tests: a real (headless) Chrome against a running copy of the app.

Run with the rest: pytest. They are skipped if Playwright's Chrome isn't
installed (install it with: python -m playwright install chromium).
"""

import threading
from datetime import date
from pathlib import Path

import pytest
from werkzeug.serving import make_server

from app import create_app
from app.extensions import db

AXE_SOURCE = (Path(__file__).parent.parent / "vendor" / "axe-4.14.0.min.js").read_text()
PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as playwright:
        try:
            launched = playwright.chromium.launch()
        except Exception as error:  # Chrome not downloaded
            pytest.skip(f"Playwright Chrome isn't installed: {error}")
        # Test visitors have already dismissed the cookie notice, so it never
        # covers a button a test is about to tap. One test checks the notice
        # itself with show_cookie_notice=True.
        # Contexts use reduced motion unless a test asks for motion=True, so
        # accessibility checks see each page's final state, not a frame halfway
        # through a fade. The tap-count tests and test_motion.py use real motion.
        original = launched.new_context

        def new_context(*args, show_cookie_notice=False, motion=False, **kwargs):
            if not motion:
                kwargs.setdefault("reduced_motion", "reduce")
            context = original(*args, **kwargs)
            if not show_cookie_notice:
                context.add_init_script("localStorage.setItem('cookie_notice_seen', '1')")
            return context

        launched.new_context = new_context
        yield launched
        launched.close()


@pytest.fixture(scope="session")
def live_app(tmp_path_factory):
    """The app on a free port, with CSRF on, as a real visitor would see it."""
    import os

    db_path = tmp_path_factory.mktemp("browser") / "browser.db"
    os.environ.update(
        {"ENV": "test", "DATABASE_URL": f"sqlite:///{db_path}", "MAIL_BACKEND": "memory"}
    )
    app = create_app({"RATELIMIT_ENABLED": False})
    with app.app_context():
        db.create_all()
        from app.models import User
        from app.utils.timeutil import utcnow

        user = User(
            email="avery@example.com",
            role="tutor",
            first_name="Avery",
            last_name="Demo",
            timezone="America/New_York",
            birth_month=1,
            birth_year=date.today().year - 30,
            email_verified_at=utcnow(),
        )
        user.set_password(PASSWORD)
        db.session.add(user)
        for email, role, first, year in [
            ("sam@example.com", "student", "Sam", date.today().year - 16),
            ("pat@example.com", "parent", "Pat", date.today().year - 40),
        ]:
            person = User(
                email=email,
                role=role,
                first_name=first,
                last_name="Demo",
                timezone="America/New_York",
                birth_month=1,
                birth_year=year,
                email_verified_at=utcnow(),
            )
            person.set_password(PASSWORD)
            db.session.add(person)
        db.session.commit()
        from app.services import availability, connections
        from app.services import tutors as tutor_service

        profile = tutor_service.get_or_create_profile(user)
        tutor_service.add_subject(profile, "Latin", "AP")
        profile.payment_mode, profile.rate_cents = "manual", 4500
        profile.setup_completed_at = utcnow()  # so /home is the dashboard
        for weekday in (4, 5, 6):  # Fri to Sun, all day, so there are always open times
            availability.add_rule(user.id, weekday, 0, 1440)
        db.session.commit()
        student = db.session.scalar(db.select(User).filter_by(email="sam@example.com"))
        connections.connect_via_invite(connections.link_invite(user), student)
        app.config["BROWSER_STUDENT_ID"] = student.id

        # The operator's admin account, and one report to look at.
        from app.services import messaging, safety

        app.config["OPERATOR_EMAIL"] = "operator@example.com"
        admin = User(
            email="operator@example.com",
            role="admin",
            first_name="Op",
            last_name="Erator",
            timezone="America/New_York",
            email_verified_at=utcnow(),
        )
        admin.set_password(PASSWORD)
        db.session.add(admin)
        db.session.commit()
        message = messaging.send(student, user, "A message someone reported")
        report = safety.report(
            user,
            target_type="message",
            target_id=message.id,
            reported=student,
            category="spam",
            note="Testing the queue",
        )
        app.config["BROWSER_REPORT_ID"] = report.id
        app.config["BROWSER_INVITE_PATH"] = f"/i/{connections.link_invite(user).token}"
        app.config["BROWSER_TUTOR_ID"] = user.id

        # Phase 7: ids for the pages that need one, so every page gets checked.
        from app.models import Learner
        from app.services import booking, tokens

        parent = db.session.scalar(db.select(User).filter_by(email="pat@example.com"))
        learner = Learner(parent_id=parent.id, first_name="Riley", grade_level="5th grade")
        db.session.add(learner)
        leaving = User(
            email="leaving@example.com",
            role="student",
            first_name="Lee",
            last_name="Demo",
            timezone="America/New_York",
            birth_month=1,
            birth_year=date.today().year - 20,
            email_verified_at=utcnow(),
            deletion_requested_at=utcnow(),
        )
        leaving.set_password(PASSWORD)
        db.session.add(leaving)
        db.session.commit()
        slot = booking.bookable_slots(user, 60)[5].starts_at
        session = booking.request_session(
            student, user, start=slot, minutes=60, subject="Latin", mode="online"
        )
        app.config["BROWSER_SESSION_ID"] = session.id
        app.config["BROWSER_LEARNER_ID"] = learner.id
        app.config["BROWSER_CONNECTION_ID"] = connections.get_connection(user.id, student.id).id
        app.config["BROWSER_RESET_PATH"] = (
            f"/auth/reset/{tokens.make_token(tokens.RESET_PASSWORD, student)}"
        )
        # Light is the default theme. The seeded people follow the browser, so
        # the "dark" runs below really check dark mode.
        db.session.execute(db.update(User).values(theme_preference="system"))
        db.session.commit()
    return app


@pytest.fixture(scope="session")
def live_server(live_app):
    app = live_app

    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(params=["light", "dark"])
def page(request, browser):
    context = browser.new_context(
        color_scheme=request.param, viewport={"width": 390, "height": 844}
    )
    # Signed-out pages: follow the browser too (the default is light).
    context.add_init_script("try { localStorage.setItem('theme', 'system') } catch (e) {}")
    tab = context.new_page()
    tab.problems = []
    # Pages like the 404 page are meant to return an error status; the browser
    # logs that as "Failed to load resource". Real problems still show up below.
    tab.on(
        "console",
        lambda m: (
            m.type == "error"
            and not m.text.startswith("Failed to load resource")
            and tab.problems.append(m.text)
        ),
    )
    tab.on(
        "response",
        lambda r: (
            r.status >= 400
            and r.request.resource_type != "document"
            and tab.problems.append(f"{r.status} {r.url}")
        ),
    )
    tab.on("pageerror", lambda error: tab.problems.append(str(error)))
    yield tab
    context.close()


def run_axe(page) -> list[dict]:
    """Accessibility violations on the current page (WCAG 2.2 A and AA)."""
    page.evaluate(AXE_SOURCE)
    result = page.evaluate(
        """() => axe.run(document, {
            runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}
        })"""
    )
    return [
        {"id": v["id"], "help": v["help"], "nodes": [n["target"] for n in v["nodes"]][:5]}
        for v in result["violations"]
    ]


def sign_in(page, base, email="avery@example.com"):
    page.goto(f"{base}/auth/login")
    page.fill("#email", email)
    page.fill("#password", PASSWORD)
    page.click("button:has-text('Sign in')")
    page.wait_for_load_state("networkidle")
    page.goto(f"{base}/account")
