import pytest

from app import create_app
from app.config import ConfigError, load_config, normalize_database_url


def test_home_page_shows_app_name(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"<title>Tutivo: scheduling and payments for tutors</title>" in response.data


def test_app_name_comes_from_setting(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_NAME", "Testname")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'x.db'}")
    app = create_app({"TESTING": True})
    page = app.test_client().get("/").data
    assert b"<title>Testname:" in page and b"Tutivo" not in page


def test_every_blueprint_is_registered(app):
    expected = {
        "public",
        "auth",
        "tutor",
        "client",
        "sessions",
        "messages",
        "payments",
        "programs",
        "account",
        "admin",
    }
    assert expected <= set(app.blueprints)


def test_page_allows_pinch_zoom(client):
    assert b"user-scalable" not in client.get("/").data


def test_production_refuses_debug():
    with pytest.raises(ConfigError, match="DEBUG"):
        load_config({"ENV": "production", "DEBUG": "true", "SECRET_KEY": "x" * 40})


def test_production_and_staging_require_secret_key():
    for environment in ("production", "staging"):
        with pytest.raises(ConfigError, match="SECRET_KEY"):
            load_config({"ENV": environment})
        with pytest.raises(ConfigError, match="SECRET_KEY"):
            load_config({"ENV": environment, "SECRET_KEY": "change-me"})


def test_development_makes_a_throwaway_secret_key():
    assert len(load_config({})["SECRET_KEY"]) >= 32


def test_production_refuses_memory_mail():
    with pytest.raises(ConfigError, match="MAIL_BACKEND"):
        load_config({"ENV": "production", "SECRET_KEY": "x" * 40, "MAIL_BACKEND": "memory"})


def test_unknown_environment_is_rejected():
    with pytest.raises(ConfigError, match="ENV"):
        load_config({"ENV": "prod"})


@pytest.mark.parametrize(
    "given, expected",
    [
        ("postgres://u:p@host/db", "postgresql+pg8000://u:p@host/db"),
        ("postgresql://u:p@host/db", "postgresql+pg8000://u:p@host/db"),
        ("sqlite:///dev.db", "sqlite:///dev.db"),
    ],
)
def test_database_url_uses_pg8000(given, expected):
    assert normalize_database_url(given) == expected
