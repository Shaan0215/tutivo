from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    FieldList,
    IntegerField,
    RadioField,
    StringField,
    TextAreaField,
)
from wtforms.validators import InputRequired, Length, NumberRange, Optional, Regexp

from app.forms import strip
from app.utils.money import parse_money_to_cents

MAX_RATE_CENTS = 100_000  # $1,000 an hour: anything above is almost surely a typo


class SubjectsStepForm(FlaskForm):
    subjects = FieldList(StringField("Subject", filters=[strip]), min_entries=1, max_entries=12)
    levels = FieldList(
        StringField("Level (optional)", filters=[strip]), min_entries=1, max_entries=12
    )


class SubjectForm(FlaskForm):
    name = StringField(
        "Subject",
        filters=[strip],
        validators=[InputRequired(message="Enter a subject."), Length(max=80)],
    )
    level = StringField(
        "Level (optional)",
        filters=[strip],
        validators=[Optional(), Length(max=40)],
        description="For example Latin I, AP, or middle school.",
    )


class WhereForm(FlaskForm):
    offers_online = BooleanField("Online")
    offers_in_person = BooleanField("In person")
    city = StringField(
        "City",
        filters=[strip],
        validators=[Length(max=80)],
        render_kw={"autocomplete": "address-level2"},
    )
    region = StringField(
        "State",
        filters=[strip],
        validators=[Length(max=80)],
        render_kw={"autocomplete": "address-level1"},
    )
    zip = StringField(
        "ZIP code",
        filters=[strip],
        validators=[
            Optional(),
            Regexp(r"^\d{5}$", message="Enter a 5-digit ZIP code."),
        ],
        render_kw={"autocomplete": "postal-code", "inputmode": "numeric"},
        description="Used to find you in search. It's never shown.",
    )

    def validate(self, extra_validators=None):
        ok = super().validate(extra_validators)
        if not (self.offers_online.data or self.offers_in_person.data):
            self.offers_online.errors = ["Choose online, in person, or both."]
            ok = False
        if self.offers_in_person.data and not self.city.data:
            self.city.errors = ["Add your city so in-person clients know where you are."]
            ok = False
        return ok


class PaymentForm(FlaskForm):
    payment_mode = RadioField(
        "How do clients pay you?",
        choices=[
            ("free", "Free. I volunteer, so no prices are shown."),
            ("manual", "I collect payment myself (Venmo, Zelle, cash, and so on)."),
        ],
        validators=[InputRequired(message="Choose how clients pay you.")],
    )
    rate = StringField(
        "Hourly rate",
        filters=[strip],
        render_kw={"inputmode": "decimal"},
        description="For example 45 or 45.50. Clients see the full price before they book.",
    )

    def validate(self, extra_validators=None):
        ok = super().validate(extra_validators)
        self.rate_cents = None
        if self.payment_mode.data == "manual":
            try:
                self.rate_cents = parse_money_to_cents(self.rate.data or "")
            except ValueError as error:
                self.rate.errors = [str(error) if self.rate.data else "Enter your hourly rate."]
                return False
            if not 0 < self.rate_cents <= MAX_RATE_CENTS:
                self.rate.errors = ["Enter a rate between $1 and $1,000 an hour."]
                return False
        return ok


class DetailsForm(FlaskForm):
    headline = StringField(
        "Headline",
        filters=[strip],
        validators=[Length(max=120)],
        description="One line, like “Latin tutor, Latin I to AP”.",
    )
    bio = TextAreaField(
        "About you",
        filters=[strip],
        validators=[Length(max=1000, message="Keep it under 1,000 characters.")],
        render_kw={"rows": 5},
    )
    listed_in_search = BooleanField("Show me in search")


class PolicyForm(FlaskForm):
    cancellation_policy_text = TextAreaField(
        "Cancellation policy",
        filters=[strip],
        validators=[Length(max=1000, message="Keep it under 1,000 characters.")],
        render_kw={"rows": 3},
        description="Shown on your profile and before anyone books.",
    )
    late_cancel_hours = IntegerField(
        "Late cancellation window (hours)",
        validators=[
            InputRequired(message="Enter a number of hours."),
            NumberRange(min=0, max=168, message="Use 0 to 168 hours."),
        ],
        render_kw={"inputmode": "numeric"},
        description="Cancelling closer to the session than this counts as a late cancellation.",
    )


class NotesForm(FlaskForm):
    tutor_notes = TextAreaField(
        "Private notes",
        filters=[strip],
        validators=[Length(max=4000, message="Keep notes under 4,000 characters.")],
        render_kw={"rows": 6},
        description="Only you can see these.",
    )
