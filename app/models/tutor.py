"""Tutor profiles and the subjects they teach.

Phase 1 creates the core profile fields. Phase 4a adds the rest (policies,
booking settings) and Phase 4h adds the Stripe fields.
"""

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.types import CreatedAtMixin, TimestampMixin

PAYMENT_MODES = ("free", "manual", "autopay")


class TutorProfile(TimestampMixin, db.Model):
    __tablename__ = "tutor_profiles"
    __table_args__ = (
        CheckConstraint(f"payment_mode IN {PAYMENT_MODES}", name="payment_mode_valid"),
        CheckConstraint("rate_cents IS NULL OR rate_cents >= 0", name="rate_not_negative"),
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
