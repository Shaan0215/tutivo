"""Form pieces shared by several blueprints."""

import re

from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField
from wtforms.validators import InputRequired, Length, Regexp

from app.services.accounts import PASSWORD_MAX, PASSWORD_MIN

_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def strip(value):
    """For text boxes with several lines: trim, and drop invisible control
    characters (line breaks and tabs stay)."""
    return _CONTROL.sub("", value).strip() if isinstance(value, str) else value


def one_line(value):
    """For single-line fields such as names: line breaks, tabs, and runs of
    spaces become one space, so a name can't spill into an email subject line
    or a calendar file."""
    return " ".join(_CONTROL.sub(" ", value).split()) if isinstance(value, str) else value


def password_field(label: str, autocomplete: str) -> PasswordField:
    return PasswordField(
        label,
        validators=[
            InputRequired(message="Enter a password."),
            Length(
                min=PASSWORD_MIN,
                max=PASSWORD_MAX,
                message=f"Use {PASSWORD_MIN} to {PASSWORD_MAX} characters.",
            ),
        ],
        render_kw={"autocomplete": autocomplete},
        description=f"At least {PASSWORD_MIN} characters. A short sentence works well.",
    )


def email_field(label: str = "Email") -> EmailField:
    return EmailField(
        label,
        filters=[one_line],
        validators=[
            InputRequired(message="Enter your email address."),
            # A light shape check. The emailed link is the real test of an address.
            Regexp(
                r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
                message="Enter an email address like name@example.com.",
            ),
            Length(max=254),
        ],
        render_kw={"autocomplete": "email"},
    )


class ButtonForm(FlaskForm):
    """A form with no fields, only CSRF protection (sign out, resend link)."""
