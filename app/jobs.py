"""Scheduled work: `flask run-jobs`.

The host runs this command every 10 to 15 minutes. Each job must be safe to
run twice in a row (if a run is repeated or overlaps, nothing happens twice).
Later phases add jobs: reminders, scheduled charges, deletions, cleanup.
"""

from collections.abc import Callable

import click
from flask import current_app
from flask.cli import with_appcontext

from app.extensions import db


def _delete_accounts() -> None:
    from app.services.data_rights import process_deletions

    process_deletions()


def _expire_requests() -> None:
    from app.services.booking import expire_requests

    expire_requests()


def _weekly_snapshot() -> None:
    from app.services.metrics import save_weekly_snapshot

    save_weekly_snapshot()


# (name, function) pairs, run in order.
JOBS: list[tuple[str, Callable[[], None]]] = [
    ("expire_requests", _expire_requests),
    ("delete_accounts", _delete_accounts),
    ("weekly_metrics", _weekly_snapshot),
]


def run_all() -> dict[str, str]:
    """Run every job. One failing job doesn't stop the others."""
    results: dict[str, str] = {}
    for name, job in JOBS:
        try:
            job()
            db.session.commit()
            results[name] = "ok"
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Job %s failed", name)
            results[name] = "failed"
    return results


@click.command("run-jobs")
@with_appcontext
def run_jobs_command() -> None:
    """Run all scheduled jobs once."""
    results = run_all()
    if not results:
        click.echo("No jobs to run.")
    for name, outcome in results.items():
        click.echo(f"{name}: {outcome}")
    if "failed" in results.values():
        raise SystemExit(1)
