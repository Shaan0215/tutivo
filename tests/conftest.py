"""Shared test setup.

Tests use a brand-new SQLite database in a temporary folder. In CI they also
run against PostgreSQL: set TEST_DATABASE_URL to a PostgreSQL URL to do that.
"""

import os

import pytest

from app import create_app
from app.extensions import db as _db


@pytest.fixture
def database_url(tmp_path):
    return os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def app(database_url, monkeypatch):
    monkeypatch.setenv("ENV", "test")
    monkeypatch.delenv("DEBUG", raising=False)
    monkeypatch.delenv("FLASK_DEBUG", raising=False)
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("MAIL_BACKEND", "memory")
    application = create_app({"TESTING": True})
    with application.app_context():
        _db.drop_all()
        _db.create_all()
        yield application
        _db.session.remove()
        _db.drop_all()


@pytest.fixture
def db(app):
    return _db


@pytest.fixture
def client(app):
    return app.test_client()
