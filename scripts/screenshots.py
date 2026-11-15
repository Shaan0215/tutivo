"""Screenshot pages at phone and desktop widths, in light and dark.

    .venv/bin/python scripts/screenshots.py OUTPUT_FOLDER [path ...]

Starts its own copy of the app with a throwaway database and a demo tutor, so
nothing real is touched. With no paths, it takes the main pages.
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
        db.session.commit()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


def main() -> int:
    from playwright.sync_api import sync_playwright

    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    paths = sys.argv[2:] or DEFAULT_PATHS
    base = start_server()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for theme in ("light", "dark"):
            for size_name, viewport in SIZES.items():
                context = browser.new_context(
                    color_scheme=theme, viewport=viewport, device_scale_factor=2
                )
                page = context.new_page()
                page.goto(f"{base}/auth/login")
                page.fill("#email", "avery@example.com")
                page.fill("#password", PASSWORD)
                page.click("button:has-text('Sign in')")
                page.wait_for_url("**/tutor/**")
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
