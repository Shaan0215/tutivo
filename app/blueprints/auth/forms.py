from datetime import date

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    HiddenField,
    PasswordField,
    RadioField,
    SelectField,
    StringField,
)
from wtforms.validators import InputRequired, Length, ValidationError

from app.forms import email_field, one_line, password_field
from app.services.accounts import PASSWORD_MAX

SIGNUP_ROLES = [
    ("tutor", "Tutor"),
    ("student", "Student"),
    ("parent", "Parent or guardian"),
]
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def year_choices(today: date | None = None) -> list[tuple[str, str]]:
    year = (today or date.today()).year
    return [("", "Year")] + [(str(y), str(y)) for y in range(year, year - 101, -1)]


class SignupStartForm(FlaskForm):
    """Step 1: account type and the neutral age screen (TRUST_AND_SAFETY.md §4)."""

    role = RadioField(
        "I'm signing up as a",
        choices=SIGNUP_ROLES,
        validators=[InputRequired(message="Choose an account type.")],
    )
    birth_month = SelectField(
        "Birth month",
        choices=[("", "Month")] + [(str(i), name) for i, name in enumerate(MONTHS, start=1)],
        validators=[InputRequired(message="Choose your birth month.")],
    )
    birth_year = SelectField("Birth year", validators=[InputRequired(message="Choose a year.")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.birth_year.choices = year_choices()


class SignupDetailsForm(FlaskForm):
    """Step 2: name, email, password, and consent."""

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
    email = email_field()
    password = password_field("Password", "new-password")
    timezone = HiddenField()
    # Unchecked by default and required (TRUST_AND_SAFETY.md §5.1).
    agree = BooleanField(
        "I agree to the Terms of Service and Privacy Policy",
        default=False,
        validators=[InputRequired(message="Agree to the Terms and Privacy Policy to continue.")],
    )


class LoginForm(FlaskForm):
    email = email_field()
    password = PasswordField(
        "Password",
        validators=[InputRequired(message="Enter your password."), Length(max=PASSWORD_MAX)],
        render_kw={"autocomplete": "current-password"},
    )
    # Unchecked by default (TRUST_AND_SAFETY.md §2).
    remember = BooleanField("Keep me signed in for 30 days", default=False)


class ForgotPasswordForm(FlaskForm):
    email = email_field()


class ResetPasswordForm(FlaskForm):
    password = password_field("New password", "new-password")


def validate_birth(form: SignupStartForm) -> tuple[int, int]:
    try:
        month, year = int(form.birth_month.data), int(form.birth_year.data)
    except (TypeError, ValueError) as error:
        raise ValidationError("Choose your birth month and year.") from error
    if not 1 <= month <= 12 or year > date.today().year:
        raise ValidationError("Choose your birth month and year.")
    return month, year
