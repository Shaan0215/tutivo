"""Payments for sessions. Phase 4g (manual mode); Phase 4h adds the Stripe fields.

In manual mode no money moves through Tutivo. A payment row only records what
is owed and whether it was paid, so tutors don't have to keep track by hand.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.types import TimestampMixin, UTCDateTime

# The full list from PLAN.md §2.3, so autopay (4h) needs no new statuses.
PAYMENT_STATUSES = (
    "unpaid",
    "client_reported",
    "scheduled",
    "flagged",
    "processing",
    "paid",
    "failed",
    "refunded",
    "partially_refunded",
    "disputed",
    "waived",
)
PAYMENT_METHODS = ("manual", "stripe")
OUTSTANDING = ("unpaid", "client_reported")


class Payment(TimestampMixin, db.Model):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(f"status IN {PAYMENT_STATUSES}", name="status_valid"),
        CheckConstraint(f"method IN {PAYMENT_METHODS}", name="method_valid"),
        CheckConstraint("amount_cents >= 0", name="amount_not_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    tutor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    payer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="unpaid")
    # The client tapped "I've paid".
    reported_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # The tutor tapped "Received".
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # The tutor last sent a reminder (at most once a day).
    reminded_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    session = relationship("TutoringSession", backref=db.backref("payment", uselist=False))
    tutor = relationship("User", foreign_keys=[tutor_id])
    payer = relationship("User", foreign_keys=[payer_id])

    @property
    def is_outstanding(self) -> bool:
        return self.status in OUTSTANDING
