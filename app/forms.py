"""Form pieces shared by several blueprints."""

from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField
from wtforms.validators import InputRequired, Length, Regexp

from app.services.accounts import PASSWORD_MAX, PASSWORD_MIN


def strip(value):
    return value.strip() if isinstance(value, str) else value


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
        filters=[strip],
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
