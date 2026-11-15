"""Tutor profiles and the subjects they teach.

Phase 1 created the core profile fields and Phase 4a added the rest. Each
setting gets its screen in the phase that uses it (booking settings in 4c and
4d, payment methods in 4g). Phase 4h adds the Stripe fields.
"""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.types import CreatedAtMixin, TimestampMixin, UTCDateTime

PAYMENT_MODES = ("free", "manual", "autopay")


class TutorProfile(TimestampMixin, db.Model):
    __tablename__ = "tutor_profiles"
    __table_args__ = (
        CheckConstraint(f"payment_mode IN {PAYMENT_MODES}", name="payment_mode_valid"),
        CheckConstraint("rate_cents IS NULL OR rate_cents >= 0", name="rate_not_negative"),
        CheckConstraint("late_cancel_hours BETWEEN 0 AND 168", name="late_cancel_hours_valid"),
        CheckConstraint("min_notice_hours BETWEEN 0 AND 336", name="min_notice_hours_valid"),
        CheckConstraint("buffer_minutes BETWEEN 0 AND 240", name="buffer_minutes_valid"),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    # The address of the public profile: /t/<slug>.
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    headline: Mapped[str | None] = mapped_column(String(120))
    bio: Mapped[str | None] = mapped_column(Text)
    # Free (volunteer) is the default, so no money appears until a tutor chooses a paid mode.
    payment_mode: Mapped[str] = mapped_column(String(8), default="free", nullable=False)
    # Hourly rate in cents (4500 means $45.00). Empty in free mode.
    rate_cents: Mapped[int | None] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    offers_online: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Off by default (TRUST_AND_SAFETY.md §4).
    offers_in_person: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    city: Mapped[str | None] = mapped_column(String(80))
    region: Mapped[str | None] = mapped_column(String(80))
    # Used for search only, never displayed.
    zip: Mapped[str | None] = mapped_column(String(10))
    # Set to true for adult tutors when the profile is created (D4). Tutors
    # under 18 are never shown in search, whatever this says: see is_searchable.
    listed_in_search: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Optional fixed prices in cents for 30, 45, and 60 minutes, e.g. {"30": 2500}.
    fixed_prices: Mapped[dict | None] = mapped_column(JSON)
    cancellation_policy_text: Mapped[str | None] = mapped_column(Text)
    # Cancelling inside this many hours before a session counts as a late cancel.
    late_cancel_hours: Mapped[int] = mapped_column(SmallInteger, default=24, nullable=False)
    # Manual mode: how clients pay, e.g. [{"method": "Venmo", "handle": "@name"}].
    # Visible only to connected clients (Phase 4g).
    payment_methods: Mapped[list | None] = mapped_column(JSON)
    default_meeting_link: Mapped[str | None] = mapped_column(String(500))
    auto_confirm: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_notice_hours: Mapped[int] = mapped_column(SmallInteger, default=12, nullable=False)
    buffer_minutes: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    # Guided setup steps the tutor has finished or skipped, e.g. ["subjects", "where"].
    setup_steps: Mapped[list | None] = mapped_column(JSON)
    # When the tutor finished guided setup.
    setup_completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    user = relationship("User", back_populates="tutor_profile")
    subjects = relationship("TutorSubject", back_populates="tutor", cascade="all, delete-orphan")

    @property
    def is_searchable(self) -> bool:
        return self.listed_in_search and self.user.is_adult()


class Subject(CreatedAtMixin, db.Model):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)


class TutorSubject(CreatedAtMixin, db.Model):
    __tablename__ = "tutor_subjects"
    __table_args__ = (UniqueConstraint("tutor_id", "subject_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tutor_id: Mapped[int] = mapped_column(
        ForeignKey("tutor_profiles.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    # For example "Latin I" or "AP". Optional.
    level: Mapped[str | None] = mapped_column(String(40))

    tutor = relationship("TutorProfile", back_populates="subjects")
    subject = relationship("Subject")
