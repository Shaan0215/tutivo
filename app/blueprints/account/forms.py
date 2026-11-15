from zoneinfo import available_timezones

from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField
from wtforms.validators import InputRequired, Length

from app.forms import email_field, one_line, password_field
from app.services.accounts import PASSWORD_MAX


def timezone_choices() -> list[tuple[str, str]]:
    zones = sorted(z for z in available_timezones() if "/" in z and not z.startswith("Etc/"))
    return [("UTC", "UTC")] + [(z, z.replace("_", " ")) for z in zones]


def current_password_field() -> PasswordField:
    return PasswordField(
        "Current password",
        validators=[
            InputRequired(message="Enter your current password."),
            Length(max=PASSWORD_MAX),
        ],
        render_kw={"autocomplete": "current-password"},
    )


class ProfileForm(FlaskForm):
    first_name = StringField(
        "First name",
        filters=[one_line],
        validators=[InputRequired(message="Enter your first name."), Length(max=50)],
        render_kw={"autocomplete": "given-name"},
    )
    last_name = StringField(
        "Last name",
        filters=[one_line],
        validators=[InputRequired(message="Enter your last name."), Length(max=50)],
        render_kw={"autocomplete": "family-name"},
    )
    timezone = SelectField("Time zone", validators=[InputRequired()])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.timezone.choices = timezone_choices()


class ChangeEmailForm(FlaskForm):
    new_email = email_field("New email")
    current_password = current_password_field()


class ChangePasswordForm(FlaskForm):
    current_password = current_password_field()
    new_password = password_field("New password", "new-password")


class DeleteAccountForm(FlaskForm):
    password = current_password_field()
