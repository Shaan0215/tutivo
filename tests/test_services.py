"""The mailer, track(), run-jobs, demo data, and migrations."""

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import func, inspect, select, text

from app import jobs
from app.extensions import db as _db
from app.models import Event, User
from app.services.email import outbox, send_email
from app.services.events import track


def test_send_email_memory_backend(app):
    send_email("a@example.com", "Hello", "Plain text body")
    assert [(m.to, m.subject) for m in outbox()] == [("a@example.com", "Hello")]
    assert outbox()[0].sender == app.config["MAIL_FROM"]


def test_send_email_console_backend(app, capsys):
    app.config["MAIL_BACKEND"] = "console"
    send_email("a@example.com", "Hello", "Plain text body")
    printed = capsys.readouterr().out
    assert "To: a@example.com" in printed and "Plain text body" in printed
    assert outbox() == []


def test_track_saves_on_commit(db):
    track("signup.completed", role="tutor")
    db.session.commit()
    event = db.session.scalar(select(Event))
    assert event.name == "signup.completed"
    assert event.payload == {"role": "tutor"}


def test_track_is_discarded_on_rollback(db):
    track("signup.completed")
    db.session.rollback()
    assert db.session.scalar(select(func.count(Event.id))) == 0


@pytest.mark.parametrize("name", ["Signup", "has space", "", "x" * 65])
def test_track_rejects_bad_names(db, name):
    with pytest.raises(ValueError):
        track(name)


def test_track_rejects_large_or_complex_payloads(db):
    with pytest.raises(TypeError):
        track("thing.done", data={"nested": True})
    with pytest.raises(ValueError):
        track("thing.done", note="x" * 600)


def test_run_jobs_twice_is_harmless(app):
    runner = app.test_cli_runner()
    first = runner.invoke(args=["run-jobs"])
    second = runner.invoke(args=["run-jobs"])
    assert first.exit_code == second.exit_code == 0
    assert "delete_accounts: ok" in first.output and "delete_accounts: ok" in second.output


def test_one_failing_job_does_not_stop_the_others(app, monkeypatch):
    ran = []

    def broken():
        raise RuntimeError("boom")

    monkeypatch.setattr(jobs, "JOBS", [("broken", broken), ("fine", lambda: ran.append(1))])
    result = app.test_cli_runner().invoke(args=["run-jobs"])
    assert ran == [1]
    assert "broken: failed" in result.output and "fine: ok" in result.output
    assert result.exit_code == 1


def test_seed_demo_is_fake_and_repeatable(app, db):
    from scripts.seed_demo import seed

    first = seed(app)
    second = seed(app)
    assert first and second == []
    users = db.session.scalars(select(User)).all()
    assert all(u.email.endswith("@example.com") and u.last_name == "Demo" for u in users)
    teen_tutor = db.session.scalar(select(User).filter_by(email="tutor.teen@example.com"))
    assert teen_tutor.tutor_profile.listed_in_search is False


def test_seed_demo_refuses_production(monkeypatch):
    from scripts import seed_demo

    monkeypatch.setenv("ENV", "production")
    monkeypatch.setattr(seed_demo, "load_dotenv", lambda: None)
    assert seed_demo.main() == 1


def test_migrations_match_models(app):
    """Running every migration produces exactly the tables the models describe."""
    _db.drop_all()
    with _db.engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    upgrade()
    with _db.engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, _db.metadata)
    assert differences == []
    downgrade(revision="base")
    assert set(inspect(_db.engine).get_table_names()) <= {"alembic_version"}
