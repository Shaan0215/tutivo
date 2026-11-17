"""Security headers, cookies, CSRF, and rate limits (TRUST_AND_SAFETY.md §2)."""

from datetime import date

import pytest

from app import create_app
from app.extensions import db as _db
from tests.conftest import FreshClient
from tests.test_auth import make_user, sign_in


def test_security_headers(client):
    headers = client.get("/").headers
    csp = headers["Content-Security-Policy"]
    for rule in [
        "default-src 'self'",
        "script-src 'self'",
        "frame-ancestors 'none'",
        "form-action 'self'",
        "base-uri 'self'",
        "object-src 'none'",
    ]:
        assert rule in csp
    assert "unsafe-inline" not in csp and "unsafe-eval" not in csp
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in headers["Permissions-Policy"]
    assert "geolocation=()" in headers["Permissions-Policy"]
    assert "Strict-Transport-Security" not in headers  # production only


def test_no_store_only_on_signed_in_pages(client, db):
    assert "no-store" not in client.get("/").headers.get("Cache-Control", "")
    make_user(db)
    sign_in(client)
    assert client.get("/account").headers["Cache-Control"] == "no-store"


def test_pages_have_no_inline_scripts(client):
    for path in ["/", "/auth/login", "/auth/signup", "/auth/forgot"]:
        page = client.get(path).get_data(as_text=True)
        assert "<script>" not in page and "onclick=" not in page
        assert 'lang="en"' in page


def test_404_page(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert b"Go to the home page" in response.data


@pytest.fixture
def strict_app(database_url, monkeypatch):
    """An app with CSRF and rate limits switched on, as in production."""
    monkeypatch.setenv("ENV", "test")
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("MAIL_BACKEND", "memory")
    app = create_app({"TESTING": True, "RATELIMIT_STORAGE_URI": "memory://"})
    app.test_client_class = FreshClient
    with app.app_context():
        _db.drop_all()
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


def test_forms_reject_missing_csrf_token(strict_app):
    client = strict_app.test_client()
    year = str(date.today().year - 30)
    response = client.post(
        "/auth/signup", data={"role": "tutor", "birth_month": "1", "birth_year": year}
    )
    assert response.status_code == 400


def test_login_locks_an_account_after_repeated_failures(strict_app):
    strict_app.config["WTF_CSRF_ENABLED"] = False
    make_user(_db)
    client = strict_app.test_client()
    for _ in range(5):
        assert sign_in(client, password="wrong password").status_code == 200
    assert sign_in(client).status_code == 429
    # Another account isn't affected.
    make_user(_db, email="other@example.com")
    assert sign_in(client, email="other@example.com").status_code == 302


def test_successful_logins_do_not_count_toward_lockout(strict_app):
    strict_app.config["WTF_CSRF_ENABLED"] = False
    make_user(_db)
    client = strict_app.test_client()
    for _ in range(7):
        assert sign_in(client).status_code == 302
        client.post("/auth/logout")


def test_secure_cookies_on_real_servers(monkeypatch):
    from app.config import load_config

    config = load_config({"ENV": "staging", "SECRET_KEY": "x" * 40})
    assert config["SESSION_COOKIE_SECURE"] and config["REMEMBER_COOKIE_SECURE"]
    assert config["SESSION_COOKIE_HTTPONLY"] and config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert not load_config({})["SESSION_COOKIE_SECURE"]


def test_single_line_fields_cant_hold_line_breaks():
    """Phase 7 security pass: names end up in email subjects and calendar files."""
    from app.forms import one_line, strip

    assert one_line("Ann\r\nBcc: x@example.com\t\x00 ") == "Ann Bcc: x@example.com"
    assert strip(" Line one\nLine two\x07 ") == "Line one\nLine two"


def test_signup_collapses_line_breaks_in_names(client, db):
    from app.blueprints.auth.forms import SignupDetailsForm

    with client.application.test_request_context(
        method="POST", data={"first_name": "Ann\nLee", "last_name": " Ng "}
    ):
        form = SignupDetailsForm(meta={"csrf": False})
        form.validate()
        assert (form.first_name.data, form.last_name.data) == ("Ann Lee", "Ng")


def test_signed_in_people_on_one_network_have_their_own_limits(strict_app):
    """A school is one IP address. One busy student mustn't lock out the rest."""
    strict_app.config["WTF_CSRF_ENABLED"] = False
    make_user(_db, email="a@example.com")
    make_user(_db, email="b@example.com")
    first, second = strict_app.test_client(), strict_app.test_client()
    sign_in(first, email="a@example.com")
    sign_in(second, email="b@example.com")
    for _ in range(10):
        assert first.get("/account/download").status_code == 200
    assert first.get("/account/download").status_code == 429
    assert second.get("/account/download").status_code == 200
