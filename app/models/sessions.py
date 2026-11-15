"""Tutoring sessions and reschedule proposals. Phase 4d.

The Python class is TutoringSession so it can't be confused with Flask's
`session` (the signed-in cookie) or SQLAlchemy's `db.session`.
"""

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.types import TimestampMixin, UTCDateTime

SESSION_STATUSES = ("requested", "confirmed", "completed", "declined", "cancelled", "no_show")
SESSION_MODES = ("online", "in_person")
PROPOSAL_STATUSES = ("open", "accepted", "declined", "withdrawn")
DURATIONS = (30, 45, 60, 90)


class TutoringSession(TimestampMixin, db.Model):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint(f"status IN {SESSION_STATUSES}", name="status_valid"),
        CheckConstraint(f"mode IN {SESSION_MODES}", name="mode_valid"),
        CheckConstraint("starts_at < ends_at", name="start_before_end"),
        CheckConstraint("price_cents >= 0", name="price_not_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tutor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Set when a parent books for one of their children.
    learner_id: Mapped[int | None] = mapped_column(ForeignKey("learners.id", ondelete="SET NULL"))
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    ends_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False)
    requested_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
    meeting_link: Mapped[str | None] = mapped_column(String(500))
    # In person: where to meet. Only the two people in the session see it.
    location_note: Mapped[str | None] = mapped_column(String(200))
    # Copied at booking, so a later rate change never changes this session.
    rate_cents_snapshot: Mapped[int | None] = mapped_column(Integer)
    # The full price shown before booking. 0 in free mode.
    price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    # Written by the client, read by the tutor.
    topics_requested: Mapped[str | None] = mapped_column(Text)
    # Written by the tutor, read by the client.
    summary: Mapped[str | None] = mapped_column(Text)
    cancelled_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cancel_reason: Mapped[str | None] = mapped_column(String(500))
    is_late_cancel: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    tutor = relationship("User", foreign_keys=[tutor_id])
    client = relationship("User", foreign_keys=[client_id])
    learner = relationship("Learner")
    proposals = relationship(
        "RescheduleProposal",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="RescheduleProposal.id",
    )

    @property
    def duration_minutes(self) -> int:
        return int((self.ends_at - self.starts_at).total_seconds() // 60)

    @property
    def open_proposal(self):
        return next((p for p in self.proposals if p.status == "open"), None)

    def is_party(self, user_id: int) -> bool:
        return user_id in (self.tutor_id, self.client_id)

    def other_party(self, user_id: int):
        return self.client if user_id == self.tutor_id else self.tutor


class RescheduleProposal(TimestampMixin, db.Model):
    __tablename__ = "reschedule_proposals"
    __table_args__ = (
        CheckConstraint(f"status IN {PROPOSAL_STATUSES}", name="status_valid"),
        CheckConstraint("new_starts_at < new_ends_at", name="start_before_end"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proposed_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    new_starts_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    new_ends_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="open")

    session = relationship("TutoringSession", back_populates="proposals")
