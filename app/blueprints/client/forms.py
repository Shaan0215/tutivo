from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, TextAreaField
from wtforms.validators import InputRequired, Length

from app.forms import one_line, strip
from app.models.people import GRADE_LEVELS


class LearnerForm(FlaskForm):
    first_name = StringField(
        "First name",
        filters=[one_line],
        validators=[InputRequired(message="Enter their first name."), Length(max=50)],
        render_kw={"autocomplete": "off"},
    )
    grade_level = SelectField(
        "Grade",
        choices=[("", "Choose a grade")] + [(g, g) for g in GRADE_LEVELS],
        validators=[InputRequired(message="Choose a grade.")],
    )
    notes = TextAreaField(
        "Notes for tutors (optional)",
        filters=[strip],
        validators=[Length(max=500, message="Keep notes under 500 characters.")],
        render_kw={"rows": 3},
        description="Don't include medical details or last names.",
    )
