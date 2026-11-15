"""Records the app keeps about itself: usage events and the audit log."""

from sqlalchemy import JSON, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.types import CreatedAtMixin


class Event(CreatedAtMixin, db.Model):
    """Something that happened, for the metrics page. Never personal content."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload: Mapped[dict | None] = mapped_column(JSON)


class AuditLog(CreatedAtMixin, db.Model):
    """Admin actions and deletions. Internal ids only, no personal data."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(32))
    # Not a foreign key: the target may be deleted, and the entry must stay.
    target_id: Mapped[int | None] = mapped_column(Integer)
    details: Mapped[dict | None] = mapped_column(JSON)


class Feedback(CreatedAtMixin, db.Model):
    """Text from the "Send feedback" link (PLAN.md §3). Shown in admin (Phase 6b)."""

    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(String(2000), nullable=False)
    # The page they were on, so the problem can be found. Path only, no query string.
    page: Mapped[str | None] = mapped_column(String(200))


class MetricSnapshot(CreatedAtMixin, db.Model):
    """The weekly numbers, saved by the scheduled job (PLAN.md Phase 6)."""

    __tablename__ = "metric_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # The Monday the week starts on, as YYYY-MM-DD.
    week_start: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)
