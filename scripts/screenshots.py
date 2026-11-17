"""Screenshot pages at phone and desktop widths, in light and dark.

    .venv/bin/python scripts/screenshots.py OUTPUT_FOLDER [--as student] [path ...]

Starts its own copy of the app with a throwaway database and made-up demo
accounts, so nothing real is touched:

- the tutor (default) has a busy week: two confirmed sessions today, two later
  in the week, one request waiting, one completed session with payment due,
  one paid session, and one unread message,
- the student (--as student) is one of that tutor's clients,
- the parent (--as parent) books for a learner, Jo, with that tutor,
- the fresh tutor (--as fresh) has finished setup and has nothing else yet,
  and the new student (--as new-student) has no tutors, for empty-state pictures.

With no paths, it takes the main pages. "{tutor}", "{student}", and
"{session}" in a path are replaced with ids.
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


def _person(email, role, first_name, age):
    from app.models import User
    from app.utils.timeutil import utcnow

    person = User(
        email=email,
        role=role,
        first_name=first_name,
        last_name="Demo",
        timezone="America/New_York",
        birth_month=1,
        birth_year=date.today().year - age,
        email_verified_at=utcnow(),
    )
    person.set_password(PASSWORD)
    return person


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
        user = _person("avery@example.com", "tutor", "Avery", 30)
        student = _person("sam@example.com", "student", "Sam", 16)
        db.session.add_all([user, student])
        riley = _person("riley@example.com", "student", "Riley", 15)
        fresh = _person("fresh@example.com", "tutor", "Jamie", 28)
        parent = _person("pat@example.com", "parent", "Pat", 42)
        new_student = _person("new@example.com", "student", "Casey", 15)
        db.session.add_all([riley, fresh, parent, new_student])
        db.session.commit()

        from datetime import timedelta

        from app.models import TutoringSession
        from app.services import availability, booking, connections, messaging, payments
        from app.services import tutors as tutor_service

        for tutor in (user, fresh):
            profile = tutor_service.get_or_create_profile(tutor)
            tutor_service.add_subject(profile, "Latin", "AP")
            profile.payment_mode, profile.rate_cents = "manual", 4500
            profile.cancellation_policy_text = "Please cancel a day ahead."
            profile.payment_methods = [
                {"method": "venmo", "handle": "avery-demo"},
                {"method": "other", "handle": "Cash at the session is fine too"},
            ]
            profile.setup_completed_at = utcnow()
            for weekday in range(7):
                availability.add_rule(tutor.id, weekday, 15 * 60 + 30, 19 * 60)
        db.session.commit()
        for client in (student, riley, parent):
            connections.connect_via_invite(connections.link_invite(user), client)
        from app.models import Learner

        learner = Learner(parent_id=parent.id, first_name="Jo", grade_level="8")
        db.session.add(learner)
        db.session.commit()
        app.config["SCREENSHOT_TUTOR_ID"] = user.id
        app.config["SCREENSHOT_STUDENT_ID"] = student.id

        # Messages: one unread for the tutor at the end.
        messaging.send(student, user, "Hi! Could we go over the ablative absolute on Tuesday?")
        messaging.send(user, student, "Sure. Bring the passage from class and we'll start there.")
        messaging.mark_read(messaging.find_conversation(user.id, student.id), user)
        messaging.send(student, user, "Thanks!")

        # Times are rounded to the half hour so they read like real bookings.
        now = utcnow()
        soon = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)

        def session(client, start, minutes=60, status="confirmed", subject="Latin", learner=None):
            row = TutoringSession(
                learner_id=learner.id if learner else None,
                tutor_id=user.id,
                client_id=client.id,
                subject=subject,
                starts_at=start,
                ends_at=start + timedelta(minutes=minutes),
                status=status,
                requested_by=client.id,
                mode="online",
                price_cents=4500 * minutes // 60,
                rate_cents_snapshot=4500,
            )
            db.session.add(row)
            db.session.commit()
            return row

        session(student, soon)
        session(riley, soon + timedelta(hours=2, minutes=30), minutes=45, subject="Latin")
        session(student, soon + timedelta(days=2))
        session(riley, soon + timedelta(days=4), minutes=45)
        session(riley, soon + timedelta(days=3, hours=1), status="requested")
        session(parent, soon + timedelta(days=1, hours=1), minutes=45, learner=learner)
        session(parent, soon + timedelta(days=5), minutes=45, learner=learner)

        due = session(student, now - timedelta(minutes=90))
        booking.complete(due, user)
        app.config["SCREENSHOT_SESSION_ID"] = due.id
        paid = session(riley, now - timedelta(days=3, minutes=90), minutes=45)
        booking.complete(paid, user)
        payment = payments.create_for_completed(paid)
        payments.confirm_received(payment, user)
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
    accounts = {
        "student": "sam@example.com",
        "parent": "pat@example.com",
        "fresh": "fresh@example.com",
        "new-student": "new@example.com",
    }
    if args[:1] == ["--as"] and len(args) > 1 and args[1] in accounts:
        email, args = accounts[args[1]], args[2:]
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
                    name = path.strip("/").replace("/", "-") or "landing"
                    target = out / f"{name}-{size_name}-{theme}.png"
                    page.screenshot(path=str(target), full_page=True)
                    print(target)
                context.close()
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
