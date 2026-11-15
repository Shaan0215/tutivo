"""How people are linked: connections between tutors and clients, invite
links, and learners (children inside a parent account). Phase 4b."""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.types import CreatedAtMixin, TimestampMixin, UTCDateTime

CONNECTION_STATUSES = ("pending", "accepted", "declined", "ended")
CONNECTION_SOURCES = ("invite", "search", "program")
GRADE_LEVELS = (
    "Pre-K",
    "Kindergarten",
    "1st grade",
    "2nd grade",
    "3rd grade",
    "4th grade",
    "5th grade",
    "6th grade",
    "7th grade",
    "8th grade",
    "9th grade",
    "10th grade",
    "11th grade",
    "12th grade",
    "College",
    "Other",
)


class Connection(TimestampMixin, db.Model):
    """A tutor and a client (a student or parent) who work together.

    Messaging and booking only exist between connected people. A connection
    starts from an invite link (connected at once), a request from search (the
    tutor accepts or declines), or a program roster (Phase 4i).
    """

    __tablename__ = "connections"
    __table_args__ = (
        UniqueConstraint("tutor_id", "client_id"),
        CheckConstraint(f"status IN {CONNECTION_STATUSES}", name="status_valid"),
        CheckConstraint(f"source IN {CONNECTION_SOURCES}", name="source_valid"),
        CheckConstraint("tutor_id != client_id", name="not_self"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tutor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(10), nullable=False)
    # Who asked. They can never accept their own request.
    requested_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(10), nullable=False)
    # Only the tutor ever sees these.
    tutor_notes: Mapped[str | None] = mapped_column(Text)
    responded_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    tutor = relationship("User", foreign_keys=[tutor_id])
    client = relationship("User", foreign_keys=[client_id])

    def other_party(self, user_id: int):
        return self.client if user_id == self.tutor_id else self.tutor


class Invite(CreatedAtMixin, db.Model):
    """A tutor's invite link. Anyone who signs up or signs in through it is
    connected to the tutor right away.

    Only a SHA-256 hash of the token is used to look invites up. The plain token
    is kept only for the reusable link, which the tutor needs to see again; a
    new link revokes the old one (TRUST_AND_SAFETY.md §2).
    """

    __tablename__ = "invites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tutor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    token: Mapped[str | None] = mapped_column(String(64))
    # Set for one-person email invites (Phase 4j). Empty for the reusable link.
    email: Mapped[str | None] = mapped_column(String(254))
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    accepted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    tutor = relationship("User", foreign_keys=[tutor_id])


class Learner(TimestampMixin, db.Model):
    """A child inside a parent's account: first name and grade only. No login,
    email, photo, or messages (TRUST_AND_SAFETY.md §4)."""

    __tablename__ = "learners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    first_name: Mapped[str] = mapped_column(String(50), nullable=False)
    grade_level: Mapped[str] = mapped_column(String(20), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500))
