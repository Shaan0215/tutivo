from flask_wtf import FlaskForm
from wtforms import HiddenField, IntegerField, RadioField, SelectField, StringField, TextAreaField
from wtforms.validators import InputRequired, Length, Optional, Regexp

from app.forms import one_line, strip


class ReviewForm(FlaskForm):
    start = IntegerField(validators=[InputRequired()])
    minutes = IntegerField(validators=[InputRequired()])
    expected_price = IntegerField(validators=[InputRequired()])
    subject = SelectField("Subject", validators=[InputRequired(message="Choose a subject.")])
    # Checked in booking.request_session(), which knows whose learners these are.
    learner_id = SelectField(
        "Who is this for?", coerce=int, validators=[Optional()], validate_choice=False, choices=[]
    )
    mode = RadioField("Where", validators=[InputRequired(message="Choose online or in person.")])
    location_note = StringField(
        "Where to meet (optional)",
        filters=[one_line],
        validators=[Length(max=200)],
        description="For example a library. Only you and the tutor see this.",
    )
    topics = TextAreaField(
        "Topics to cover (optional)",
        filters=[strip],
        validators=[Length(max=4000)],
        render_kw={"rows": 3},
    )


class CancelForm(FlaskForm):
    reason = StringField(
        "Reason (optional)",
        filters=[one_line],
        validators=[Length(max=500)],
        description="Shared with the other person.",
    )


class SummaryForm(FlaskForm):
    summary = TextAreaField(
        "Summary",
        filters=[strip],
        validators=[Length(max=4000, message="Keep it under 4,000 characters.")],
        render_kw={"rows": 5},
        description="What you covered and what to practice. The client can read this.",
    )


class TopicsForm(FlaskForm):
    topics = TextAreaField(
        "Topics to cover",
        filters=[strip],
        validators=[Length(max=4000, message="Keep it under 4,000 characters.")],
        render_kw={"rows": 3},
    )


class PlaceForm(FlaskForm):
    meeting_link = StringField(
        "Meeting link",
        filters=[one_line],
        validators=[
            Optional(),
            Length(max=500),
            # https only: other schemes (like javascript:) could run code when clicked.
            Regexp(
                r"^https://[^\s/$.?#][^\s]*$",
                message="Paste the full link, starting with https://",
            ),
        ],
    )
    location_note = StringField("Where to meet", filters=[one_line], validators=[Length(max=200)])


class ProposeForm(FlaskForm):
    start = HiddenField(validators=[InputRequired()])
