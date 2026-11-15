"""Command-line tools for the operator."""

import click
from flask.cli import with_appcontext

from app.extensions import db
from app.services.accounts import PASSWORD_MIN, find_by_email
from app.utils.timeutil import utcnow


@click.command("create-admin")
@click.option("--email", prompt=True)
@click.option("--first-name", prompt=True)
@click.option("--last-name", prompt=True)
@click.password_option(prompt="Password")
@with_appcontext
def create_admin_command(email: str, first_name: str, last_name: str, password: str) -> None:
    """Create an admin account. Admins can only be made here, never on the web."""
    from flask import current_app

    from app.models import AuditLog, User

    if len(password) < PASSWORD_MIN:
        raise click.ClickException(f"Use at least {PASSWORD_MIN} characters.")
    if find_by_email(email):
        raise click.ClickException("An account with that email already exists.")
    user = User(
        email=email,
        role="admin",
        first_name=first_name,
        last_name=last_name,
        timezone=current_app.config["DEFAULT_TIMEZONE"],
        email_verified_at=utcnow(),
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    db.session.add(AuditLog(action="admin.created", target_type="user", target_id=user.id))
    db.session.commit()
    click.echo(f"Admin account {user.id} created.")
