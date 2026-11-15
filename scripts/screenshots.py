"""Screenshot pages at phone and desktop widths, in light and dark.

    .venv/bin/python scripts/screenshots.py OUTPUT_FOLDER [--as student] [path ...]

Starts its own copy of the app with a throwaway database, a demo tutor with
open times, and a demo student connected to them, so nothing real is touched.
Signs in as the tutor unless --as student is given. With no paths, it takes
the main pages. "{tutor}", "{student}", and "{session}" in a path are replaced with ids.
"""

import os
import sys
import tempfile
import threading
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DEFAULT_PATHS = ["/", "/dev/components", "/auth/signup", "/auth/login", "/account"]
SIZES = {"390": {"width": 390, "height": 844}, "1440": {"width": 1440, "height": 900}}
PASSWORD = "demo-password-123"


def start_server():
    from werkzeug.serving import make_server

    db_file = Path(tempfile.mkdtemp()) / "screens.db"
    os.environ.update({"ENV": "test", "DATABASE_URL": f"sqlite:///{db_file}"})
    os.environ["MAIL_BACKEND"] = "memory"

    from app import create_app
    from app.extensions import db
    from app.models import User
    from app.utils.timeutil import utcnow

    app = create_app({"RATELIMIT_ENABLED": False})
    with app.app_context():
        db.create_all()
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
        student = User(
            email="sam@example.com",
            role="student",
            first_name="Sam",
            last_name="Demo",
            timezone="America/New_York",
            birth_month=1,
            birth_year=date.today().year - 16,
            email_verified_at=utcnow(),
        )
        student.set_password(PASSWORD)
        db.session.add(student)
        db.session.commit()

        from app.services import availability, connections
        from app.services import tutors as tutor_service

        profile = tutor_service.get_or_create_profile(user)
        tutor_service.add_subject(profile, "Latin", "AP")
        profile.payment_mode, profile.rate_cents = "manual", 4500
        profile.cancellation_policy_text = "Please cancel a day ahead."
        profile.setup_completed_at = utcnow()
        for weekday in range(7):
            availability.add_rule(user.id, weekday, 15 * 60 + 30, 19 * 60)
        db.session.commit()
        connections.connect_via_invite(connections.link_invite(user), student)
        app.config["SCREENSHOT_TUTOR_ID"] = user.id
        app.config["SCREENSHOT_STUDENT_ID"] = student.id
        from app.services import messaging

        messaging.send(student, user, "Hi! Could we go over the ablative absolute on Tuesday?")
        messaging.send(user, student, "Sure. Bring the passage from class and we'll start there.")
        messaging.send(student, user, "Thanks!")

        from datetime import timedelta

        from app.models import TutoringSession
        from app.services import booking

        profile.payment_methods = [
            {"method": "venmo", "handle": "avery-demo"},
            {"method": "other", "handle": "Cash at the session is fine too"},
        ]
        start = utcnow() - timedelta(minutes=90)
        past = TutoringSession(
            tutor_id=user.id,
            client_id=student.id,
            subject="Latin",
            starts_at=start,
            ends_at=start + timedelta(hours=1),
            status="confirmed",
            requested_by=student.id,
            mode="online",
            price_cents=4500,
            rate_cents_snapshot=4500,
        )
        db.session.add(past)
        db.session.commit()
        booking.complete(past, user)
        app.config["SCREENSHOT_SESSION_ID"] = past.id
        # Follow the browser's light or dark setting, so both get pictures.
        db.session.execute(db.update(User).values(theme_preference="system"))
        db.session.commit()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}", app


def main() -> int:
    from playwright.sync_api import sync_playwright

    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    args = sys.argv[2:]
    email = "avery@example.com"
    if args[:2] == ["--as", "student"]:
        email, args = "sam@example.com", args[2:]
    paths = args or DEFAULT_PATHS
    base, app = start_server()
    paths = [
        p.replace("{tutor}", str(app.config["SCREENSHOT_TUTOR_ID"]))
        .replace("{student}", str(app.config["SCREENSHOT_STUDENT_ID"]))
        .replace("{session}", str(app.config["SCREENSHOT_SESSION_ID"]))
        for p in paths
    ]

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for theme in ("light", "dark"):
            for size_name, viewport in SIZES.items():
                context = browser.new_context(
                    color_scheme=theme, viewport=viewport, device_scale_factor=2
                )
                context.add_init_script(
                    "try { localStorage.setItem('theme', 'system') } catch (e) {}"
                )
                page = context.new_page()
                page.goto(f"{base}/auth/login")
                page.fill("#email", email)
                page.fill("#password", PASSWORD)
                page.click("button:has-text('Sign in')")
                page.wait_for_load_state("networkidle")
                for path in paths:
                    page.goto(base + path)
                    page.wait_for_load_state("networkidle")
                    name = path.strip("/").replace("/", "-") or "home"
                    target = out / f"{name}-{size_name}-{theme}.png"
                    page.screenshot(path=str(target), full_page=True)
                    print(target)
                context.close()
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
