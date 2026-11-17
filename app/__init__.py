"""Tutivo: create_app() builds and configures the Flask application."""

import os

from flask import Flask, render_template
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.config import ConfigError, load_config
from app.extensions import csrf, db, limiter, login_manager, migrate


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(load_config())
    if overrides:
        app.config.update(overrides)

    if app.config["ENV"] == "production" and app.debug:
        raise ConfigError("Debug mode can't be on when ENV=production.")

    os.makedirs(app.instance_path, exist_ok=True)

    if app.config["ENV"] in ("staging", "production"):
        # Render's proxy sits in front of the app. Trust its one hop for the
        # visitor's real IP address (rate limits) and for https links.
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    from app.security import init_security

    init_security(app)
    _register_error_pages(app)
    _register_deletion_gate(app)

    from app import models  # noqa: F401  (registers the tables with SQLAlchemy)

    _register_blueprints(app)
    _register_commands(app)

    from app.navigation import (
        is_current,
        nav_count_word,
        nav_counts,
        nav_for_current_user,
        nav_groups,
    )
    from app.utils.money import format_cents, format_cents_prose

    _register_filters(app)

    @app.context_processor
    def inject_globals():
        return {
            "app_name": app.config["APP_NAME"],
            "operator_name": app.config["OPERATOR_NAME"] or "its operator",
            "nav_items": nav_for_current_user,
            "is_current": is_current,
            "nav_counts": nav_counts,
            "nav_groups": nav_groups,
            "nav_count_word": nav_count_word,
            "show_test_banner": app.config["SHOW_TEST_BANNER"],
            "photo_url": _photo_url,
            "format_cents": format_cents,
            "format_cents_prose": format_cents_prose,
            "format_hours": _format_hours,
        }

    return app


def _register_filters(app: Flask) -> None:
    """Date and time formatting in the viewer's time zone (DESIGN.md §9)."""
    from datetime import timedelta

    from flask_login import current_user

    from app.utils.timeutil import format_date, format_time, utc_to_local

    def viewer_tz() -> str:
        if current_user.is_authenticated:
            return current_user.timezone
        return app.config["DEFAULT_TIMEZONE"]

    @app.template_filter("local_date")
    def local_date(moment, end=False):
        local = utc_to_local(moment, viewer_tz())
        # A block that ends at midnight belongs to the day before.
        if end and local.hour == 0 and local.minute == 0:
            local -= timedelta(minutes=1)
        return local.date()

    app.add_template_filter(format_date, "day_label")
    app.add_template_filter(format_time, "clock")

    @app.template_filter("day_label_local")
    def day_label_local(moment):
        return format_date(utc_to_local(moment, viewer_tz()))

    @app.template_filter("clock_local")
    def clock_local(moment):
        return format_time(utc_to_local(moment, viewer_tz()))

    @app.template_filter("when")
    def when(session):
        """Tue, Nov 18 · 4:00 to 5:00 PM, with the zone if the two people differ."""
        from app.utils.timeutil import format_session_time

        other = session.other_party(current_user.id) if current_user.is_authenticated else None
        return format_session_time(
            session.starts_at, session.ends_at, viewer_tz(), other.timezone if other else None
        )


def _format_hours(value: float) -> str:
    from app.services.payments import format_hours

    return format_hours(value)


def _photo_url(user) -> str | None:
    from flask import url_for

    return url_for("public.media", key=user.photo_key) if user and user.photo_key else None


def _register_blueprints(app: Flask) -> None:
    from app.blueprints import ALL_BLUEPRINTS

    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint)

    if app.config["ENV"] in ("development", "test"):
        from app.blueprints.dev import bp as dev

        app.register_blueprint(dev)


def _register_commands(app: Flask) -> None:
    from app.cli import create_admin_command
    from app.jobs import run_jobs_command

    app.cli.add_command(run_jobs_command)
    app.cli.add_command(create_admin_command)


def _register_deletion_gate(app: Flask) -> None:
    """While an account waits to be deleted, its owner only sees the "Keep my
    account" screen (TRUST_AND_SAFETY.md §6)."""
    from flask import redirect, request, url_for
    from flask_login import current_user

    allowed = {"account.deletion_pending", "account.keep_account", "auth.logout", "static"}

    @app.before_request
    def deletion_gate():
        if (
            current_user.is_authenticated
            and current_user.deletion_requested_at is not None
            and request.endpoint not in allowed
        ):
            return redirect(url_for("account.deletion_pending"))


def _register_error_pages(app: Flask) -> None:
    """Plain error pages with a way back. Designed versions arrive in Phase 3."""

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(429)
    def too_many_requests(error):
        return render_template("errors/429.html"), 429

    @app.errorhandler(500)
    def server_error(error):
        return render_template("errors/500.html"), 500

    from flask_wtf.csrf import CSRFError

    def other_error(status: int, heading: str, message: str):
        from urllib.parse import urlsplit

        from flask import request

        from app.security import is_safe_next_url

        # Back to the page they came from, when it's on this site.
        back = urlsplit(request.referrer or "")
        back_path = back.path + (f"?{back.query}" if back.query else "")
        if back.netloc == request.host and is_safe_next_url(back_path):
            back_url, back_label = back_path, "Go back"
        else:
            back_url, back_label = "/", "Go to the home page"
        page = render_template(
            "errors/error.html",
            heading=heading,
            message=message,
            back_url=back_url,
            back_label=back_label,
        )
        return page, status

    @app.errorhandler(CSRFError)
    def form_expired(error):
        return other_error(
            400,
            "This form expired",
            "The page was open too long, so the form stopped working. Go back, reload the "
            "page, and try again. Nothing was changed.",
        )

    @app.errorhandler(400)
    def bad_request(error):
        return other_error(
            400, "Something went wrong", "That request couldn't be understood. Nothing was changed."
        )

    @app.errorhandler(403)
    def forbidden(error):
        return other_error(403, "No access", "You don't have access to that page.")

    @app.errorhandler(405)
    def wrong_method(error):
        return other_error(405, "Page not found", "That page can't be opened this way.")

    @app.errorhandler(413)
    def too_large(error):
        return other_error(
            413,
            "That file is too large",
            "Photos can be up to 5 MB. Choose a smaller one and try again.",
        )


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """SQLite ignores foreign keys unless asked. PostgreSQL always checks them."""
    if type(dbapi_connection).__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
