"""Tutivo: create_app() builds and configures the Flask application."""

import os

from flask import Flask
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.config import ConfigError, load_config
from app.extensions import db, migrate


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(load_config())
    if overrides:
        app.config.update(overrides)

    if app.config["ENV"] == "production" and app.debug:
        raise ConfigError("Debug mode can't be on when ENV=production.")

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)

    from app import models  # noqa: F401  (registers the tables with SQLAlchemy)

    _register_blueprints(app)
    _register_commands(app)

    @app.context_processor
    def inject_app_name():
        return {"app_name": app.config["APP_NAME"]}

    return app


def _register_blueprints(app: Flask) -> None:
    from app.blueprints import ALL_BLUEPRINTS

    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint)


def _register_commands(app: Flask) -> None:
    from app.jobs import run_jobs_command

    app.cli.add_command(run_jobs_command)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """SQLite ignores foreign keys unless asked. PostgreSQL always checks them."""
    if type(dbapi_connection).__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
