"""Sending email.

Everything sends through send_email(). Which backend is used comes from the
MAIL_BACKEND setting:

- console: prints the email in the terminal (local development).
- memory: keeps it in a list, so tests can check what was sent.

A real provider (Resend or Postmark) is added in Phase 5.
"""

import sys
from dataclasses import dataclass

from flask import current_app, has_request_context, url_for


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    text: str
    html: str | None = None
    sender: str = ""


def outbox() -> list[Email]:
    """Emails sent with the memory backend (tests only)."""
    return current_app.extensions.setdefault("tutivo_outbox", [])


def footer_text() -> str:
    """The last lines of every email: who runs Tutivo and how to reach them (§5.4)."""
    config = current_app.config
    operator = config["OPERATOR_NAME"] or "its operator"
    return f"{config['APP_NAME']} is run by {operator}. Contact: {external_url('public.contact')}"


def send_email(to: str, subject: str, text: str, html: str | None = None) -> Email:
    text = f"{text.rstrip()}\n\n--\n{footer_text()}\n"
    message = Email(
        to=to, subject=subject, text=text, html=html, sender=current_app.config["MAIL_FROM"]
    )
    backend = current_app.config["MAIL_BACKEND"]
    if backend == "console":
        _print_to_console(message)
    elif backend == "memory":
        outbox().append(message)
    else:
        raise RuntimeError(f"Unknown MAIL_BACKEND {backend!r}.")
    return message


def _print_to_console(message: Email) -> None:
    line = "-" * 72
    sys.stdout.write(
        f"\n{line}\nEmail (not sent, printed by the console mailer)\n"
        f"From: {message.sender}\nTo: {message.to}\nSubject: {message.subject}\n\n"
        f"{message.text}\n{line}\n"
    )
    sys.stdout.flush()


def external_url(endpoint: str, **values) -> str:
    """A full link for emails. Works inside a web request and in scheduled jobs."""
    if has_request_context():
        return url_for(endpoint, _external=True, **values)
    with current_app.test_request_context(base_url=current_app.config["BASE_URL"]):
        return url_for(endpoint, _external=True, **values)
