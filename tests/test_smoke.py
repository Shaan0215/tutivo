"""Smoke tests: does the current app start and serve its public pages?

These run against a brand-new database in a temporary folder, so the old
tutorhub.db is never opened.
"""

import importlib
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    sqlite3.connect(db_path).executescript((ROOT / "schema.sql").read_text())
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    # Flask-Session writes session files to the working folder.
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(ROOT))
    sys.modules.pop("app", None)
    app_module = importlib.import_module("app")
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as client:
        yield client


@pytest.mark.parametrize("path", ["/", "/login", "/register"])
def test_public_pages_load(client, path):
    response = client.get(path)
    assert response.status_code == 200


def test_signed_out_home_redirects_to_login(client):
    response = client.get("/home")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
