from datetime import date, datetime

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, Integer, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.types import TimestampMixin, UTCDateTime

ROLES = ("tutor", "student", "parent", "sponsor", "admin")
THEMES = ("system", "light", "dark")

# Age groups (TRUST_AND_SAFETY.md §4). Only birth month and year are stored.
UNDER_13 = "under_13"
TEEN = "13_17"
ADULT = "18_plus"


def age_in_years(birth_month: int, birth_year: int, today: date) -> int:
    """Age in whole years, from birth month and year only.

    The day is never collected, so during the birth month we can't tell whether
    the birthday has passed. We assume it hasn't: protections for younger users
    lift at the start of the month after the birthday, never early.
    """
    age = today.year - birth_year
    if today.month <= birth_month:
        age -= 1
    return age


def age_group_for(birth_month: int, birth_year: int, today: date) -> str:
    age = age_in_years(birth_month, birth_year, today)
    if age < 13:
        return UNDER_13
    if age < 18:
        return TEEN
    return ADULT


class User(UserMixin, TimestampMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(f"role IN {ROLES}", name="role_valid"),
        CheckConstraint(f"theme_preference IN {THEMES}", name="theme_valid"),
        CheckConstraint("birth_month BETWEEN 1 AND 12", name="birth_month_valid"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Always stored lowercase, which makes the unique check case-insensitive.
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    first_name: Mapped[str] = mapped_column(String(50), nullable=False)
    last_name: Mapped[str] = mapped_column(String(50), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    # Storage key of the profile photo (a random name). Empty means initials.
    photo_key: Mapped[str | None] = mapped_column(String(80))
    # Used only to work out the age group. Never shown. Empty only for admin
    # accounts made from the command line.
    birth_month: Mapped[int | None] = mapped_column(SmallInteger)
    birth_year: Mapped[int | None] = mapped_column(SmallInteger)
    accepted_terms_version: Mapped[str | None] = mapped_column(String(20))
    accepted_terms_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    theme_preference: Mapped[str] = mapped_column(String(8), default="system", nullable=False)
    # Raising this number signs the user out everywhere (Phase 2).
    session_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    deactivated_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    deletion_requested_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    tutor_profile = relationship("TutorProfile", back_populates="user", uselist=False)

    @validates("email")
    def _normalize_email(self, key, value: str) -> str:
        return value.strip().lower()

    def get_id(self) -> str:
        """What the session cookie stores: id plus session version (see app/security.py)."""
        return f"{self.id}:{self.session_version}"

    @property
    def is_active(self) -> bool:
        return self.deactivated_at is None

    @property
    def is_available(self) -> bool:
        """Can others reach this person? Not while deactivated or waiting to be deleted."""
        return self.deactivated_at is None and self.deletion_requested_at is None

    @property
    def is_verified(self) -> bool:
        return self.email_verified_at is not None

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def age_group(self, today: date | None = None) -> str | None:
        if self.birth_month is None or self.birth_year is None:
            return None
        return age_group_for(self.birth_month, self.birth_year, today or date.today())

    def is_adult(self, today: date | None = None) -> bool:
        return self.age_group(today) == ADULT

    @property
    def display_name(self) -> str:
        """The name shown to other people.

        Users aged 13 to 17 appear as first name plus last initial
        (TRUST_AND_SAFETY.md §4). Connected users may see more in later phases.
        """
        if self.age_group() == TEEN:
            return f"{self.first_name} {self.last_name[:1]}."
        return f"{self.first_name} {self.last_name}"

    def __repr__(self) -> str:
        return f"<User {self.id} {self.role}>"
