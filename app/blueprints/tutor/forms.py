from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FieldList,
    IntegerField,
    RadioField,
    SelectField,
    SelectMultipleField,
    StringField,
    TextAreaField,
)
from wtforms.validators import InputRequired, Length, NumberRange, Optional, Regexp
from wtforms.widgets import CheckboxInput, ListWidget

from app.forms import one_line, strip
from app.models.availability import WEEKDAYS
from app.utils.money import parse_money_to_cents
from app.utils.timeutil import parse_time_input

MAX_RATE_CENTS = 100_000  # $1,000 an hour: anything above is almost surely a typo


class SubjectsStepForm(FlaskForm):
    subjects = FieldList(StringField("Subject", filters=[one_line]), min_entries=1, max_entries=12)
    levels = FieldList(
        StringField("Level (optional)", filters=[one_line]), min_entries=1, max_entries=12
    )


class SubjectForm(FlaskForm):
    name = StringField(
        "Subject",
        filters=[one_line],
        validators=[InputRequired(message="Enter a subject."), Length(max=80)],
    )
    level = StringField(
        "Level (optional)",
        filters=[one_line],
        validators=[Optional(), Length(max=40)],
        description="For example Latin I, AP, or middle school.",
    )


class WhereForm(FlaskForm):
    offers_online = BooleanField("Online")
    offers_in_person = BooleanField("In person")
    city = StringField(
        "City",
        filters=[one_line],
        validators=[Length(max=80)],
        render_kw={"autocomplete": "address-level2"},
    )
    region = StringField(
        "State",
        filters=[one_line],
        validators=[Length(max=80)],
        render_kw={"autocomplete": "address-level1"},
    )
    zip = StringField(
        "ZIP code",
        filters=[one_line],
        validators=[
            Optional(),
            Regexp(r"^\d{5}$", message="Enter a 5-digit ZIP code."),
        ],
        render_kw={"autocomplete": "postal-code", "inputmode": "numeric"},
        description="Used to find you in search. It's never shown.",
    )
    default_meeting_link = StringField(
        "Your meeting link (optional)",
        filters=[one_line],
        validators=[
            Optional(),
            Length(max=500),
            Regexp(r"^https://\S+$", message="Paste the full link, starting with https://"),
        ],
        description="Your Zoom, Meet, or Teams link. Added to online sessions for you.",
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
        filters=[one_line],
        render_kw={"inputmode": "decimal"},
        description="For example 45 or 45.50. Clients see the full price before they book.",
    )
    price_30 = StringField("30 minutes", filters=[one_line], render_kw={"inputmode": "decimal"})
    price_45 = StringField("45 minutes", filters=[one_line], render_kw={"inputmode": "decimal"})
    price_60 = StringField("60 minutes", filters=[one_line], render_kw={"inputmode": "decimal"})

    def validate(self, extra_validators=None):
        ok = super().validate(extra_validators)
        self.rate_cents = None
        self.fixed_prices = {}
        if self.payment_mode.data == "manual":
            for minutes in ("30", "45", "60"):
                field = getattr(self, f"price_{minutes}")
                if not field.data:
                    continue
                try:
                    cents = parse_money_to_cents(field.data)
                except ValueError as error:
                    field.errors = [str(error)]
                    ok = False
                    continue
                if not 0 < cents <= MAX_RATE_CENTS:
                    field.errors = ["Enter a price between $1 and $1,000."]
                    ok = False
                    continue
                self.fixed_prices[minutes] = cents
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
        filters=[one_line],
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


class MultiCheckboxField(SelectMultipleField):
    """A set of checkboxes (the default draws a multi-select list)."""

    widget = ListWidget(prefix_label=False)
    option_widget = CheckboxInput()


class HoursForm(FlaskForm):
    """Add weekly hours to one or more days. Times are typed the way people
    write them ("4pm", "4:00 PM", "16:00")."""

    days = MultiCheckboxField(
        "Days",
        choices=[(str(i), name[:3]) for i, name in enumerate(WEEKDAYS)],
        validators=[InputRequired(message="Choose at least one day.")],
    )
    start = StringField(
        "From",
        filters=[one_line],
        validators=[InputRequired(message="Enter a start time, like 4:00 PM.")],
        render_kw={"autocomplete": "off"},
        description="Like 4pm or 16:00.",
    )
    end = StringField(
        "To",
        filters=[one_line],
        validators=[InputRequired(message="Enter an end time, like 6:00 PM.")],
        render_kw={"autocomplete": "off"},
    )

    def validate(self, extra_validators=None):
        ok = super().validate(extra_validators)
        self.start_minute = self.end_minute = None
        for name in ("start", "end"):
            field = getattr(self, name)
            if not field.data:
                continue
            try:
                clock = parse_time_input(field.data)
            except ValueError as error:
                field.errors = [str(error)]
                ok = False
                continue
            minute = clock.hour * 60 + clock.minute
            if name == "end" and minute == 0:
                minute = 1440  # "12am" as an end time means midnight
            setattr(self, f"{name}_minute", minute)
        if ok and self.start_minute >= self.end_minute:
            self.end.errors = ["The end time must be after the start time."]
            ok = False
        return ok


NOTICE_CHOICES = [(0, "No minimum"), (1, "1 hour"), (2, "2 hours"), (4, "4 hours")] + [
    (12, "12 hours"),
    (24, "1 day"),
    (48, "2 days"),
]
BUFFER_CHOICES = [(0, "No break"), (10, "10 minutes"), (15, "15 minutes"), (30, "30 minutes")]


class BookingRulesForm(FlaskForm):
    min_notice_hours = SelectField(
        "Minimum notice",
        coerce=int,
        choices=NOTICE_CHOICES,
        description="How far ahead clients must book.",
    )
    buffer_minutes = SelectField(
        "Break between sessions",
        coerce=int,
        choices=BUFFER_CHOICES,
        description="Kept free before and after each session.",
    )


class BlockForm(FlaskForm):
    first_day = DateField("First day", validators=[InputRequired(message="Choose a date.")])
    last_day = DateField(
        "Last day",
        validators=[Optional()],
        description="Leave empty to block one day.",
    )


class PaymentMethodsForm(FlaskForm):
    """How connected clients can pay. Only connected clients ever see these."""

    venmo = StringField("Venmo username", filters=[one_line], description="Without the @.")
    paypal = StringField(
        "PayPal.me name", filters=[one_line], description="From paypal.me/yourname."
    )
    cashapp = StringField("Cash App $cashtag", filters=[one_line], description="Without the $.")
    zelle = StringField("Zelle email", filters=[one_line], render_kw={"inputmode": "email"})
    other = StringField(
        "Other ways to pay",
        filters=[one_line],
        description="For example: cash or check at the session.",
    )
