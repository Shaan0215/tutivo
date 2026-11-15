"""When a tutor can be booked. Phase 4c.

Weekly hours are stored as clock times in the tutor's own time zone
(Monday 4:00 to 6:00 PM), because that's what stays the same week to week,
even across daylight saving changes. Days off are stored as UTC moments.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Integer, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.types import CreatedAtMixin, UTCDateTime

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


class AvailabilityRule(CreatedAtMixin, db.Model):
    __tablename__ = "availability_rules"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_valid"),
        CheckConstraint("start_minute >= 0 AND end_minute <= 1440", name="minutes_in_day"),
        CheckConstraint("start_minute < end_minute", name="start_before_end"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tutor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # 0 is Monday, matching Python's date.weekday().
    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    # Minutes after midnight in the tutor's time zone: 960 is 4:00 PM.
    start_minute: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    end_minute: Mapped[int] = mapped_column(SmallInteger, nullable=False)


class AvailabilityBlock(CreatedAtMixin, db.Model):
    """Time off: nobody can book inside it."""

    __tablename__ = "availability_blocks"
    __table_args__ = (CheckConstraint("starts_at < ends_at", name="start_before_end"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tutor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
