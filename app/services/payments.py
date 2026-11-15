"""Manual payments and earnings. Phase 4g (PLAN.md §2.1 and §2.2).

Money never moves through Tutivo in manual mode. A payment is created when a
paid session is marked completed. The client can tap "I've paid", and the tutor
taps "Received". Reminders are only ever sent when the tutor asks.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import quote, urlencode

from sqlalchemy import func

from app.extensions import db
from app.models import Payment, TutoringSession, User
from app.models.payments import OUTSTANDING
from app.services.email import external_url, send_email
from app.services.events import track
from app.utils.money import format_cents_prose
from app.utils.timeutil import utc_to_local, utcnow

REMINDER_GAP = timedelta(hours=24)


class PaymentError(ValueError):
    """Why something can't be done, in words to show the person."""


# --- How to pay a tutor ------------------------------------------------------------


@dataclass(frozen=True)
class Method:
    key: str
    label: str
    field_label: str
    pattern: str
    help: str


METHODS = [
    Method("venmo", "Venmo", "Venmo username", r"^[A-Za-z0-9_-]{5,30}$", "Without the @."),
    Method(
        "paypal", "PayPal", "PayPal.me name", r"^[A-Za-z0-9]{1,20}$", "From paypal.me/yourname."
    ),
    Method("cashapp", "Cash App", "Cash App $cashtag", r"^[A-Za-z0-9_]{1,20}$", "Without the $."),
    # Email only: Tutivo never collects phone numbers (TRUST_AND_SAFETY.md §1).
    Method("zelle", "Zelle", "Zelle email", r"^[^@\s]+@[^@\s]+\.[^@\s]+$", "The email Zelle uses."),
    Method(
        "other", "Other", "Other ways to pay", r"^.{1,100}$", "For example: cash at the session."
    ),
]
METHODS_BY_KEY = {m.key: m for m in METHODS}


def clean_handle(key: str, value: str) -> str:
    value = (value or "").strip()
    if key in ("venmo", "cashapp"):
        value = value.lstrip("@$")
    return value


def validate_methods(values: dict[str, str]) -> tuple[list[dict], dict[str, str]]:
    """Returns (methods to save, errors by field)."""
    saved, errors = [], {}
    for method in METHODS:
        handle = clean_handle(method.key, values.get(method.key, ""))
        if not handle:
            continue
        if not re.match(method.pattern, handle):
            errors[method.key] = f"That doesn't look like a {method.field_label.lower()}."
            continue
        saved.append({"method": method.key, "handle": handle})
    return saved, errors


def pay_options(tutor: User, amount_cents: int, note: str) -> list[dict]:
    """Buttons for the client: a link with the amount filled in where the service
    supports it, or the handle to copy (Zelle) or read (Other)."""
    dollars = f"{amount_cents / 100:.2f}"
    options = []
    for entry in (tutor.tutor_profile.payment_methods or []) if tutor.tutor_profile else []:
        key, handle = entry.get("method"), entry.get("handle", "")
        method = METHODS_BY_KEY.get(key)
        if method is None:
            continue
        link = None
        if key == "venmo":
            query = urlencode({"txn": "pay", "amount": dollars, "note": note})
            link = f"https://venmo.com/{quote(handle)}?{query}"
        elif key == "paypal":
            link = f"https://paypal.me/{quote(handle)}/{dollars}USD"
        elif key == "cashapp":
            link = f"https://cash.app/${quote(handle)}/{dollars}"
        options.append({"key": key, "label": method.label, "handle": handle, "link": link})
    return options


# --- The payment lifecycle ------------------------------------------------------------


def create_for_completed(session: TutoringSession) -> Payment | None:
    """A completed paid session becomes "Payment due". Free sessions never do."""
    profile = session.tutor.tutor_profile
    if session.price_cents <= 0 or profile is None or profile.payment_mode == "free":
        return None
    existing = db.session.scalar(db.select(Payment).filter_by(session_id=session.id))
    if existing is not None:
        return existing
    payment = Payment(
        session_id=session.id,
        tutor_id=session.tutor_id,
        payer_id=session.client_id,
        amount_cents=session.price_cents,  # always the price shown at booking
        method="manual",
        status="unpaid",
    )
    db.session.add(payment)
    db.session.commit()
    return payment


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PaymentError(message)


def report_paid(payment: Payment, user: User) -> None:
    _require(user.id == payment.payer_id, "Only the person paying can mark this as paid.")
    _require(payment.status == "unpaid", "This payment isn't waiting to be paid.")
    payment.status = "client_reported"
    payment.reported_at = utcnow()
    track("payment.reported", user_id=user.id)
    db.session.commit()


def confirm_received(payment: Payment, user: User) -> None:
    _require(user.id == payment.tutor_id, "Only the tutor can confirm a payment.")
    _require(payment.status in OUTSTANDING, "This payment isn't outstanding.")
    payment.status = "paid"
    payment.confirmed_at = utcnow()
    track("payment.received", user_id=user.id)
    db.session.commit()


def mark_unpaid(payment: Payment, user: User) -> None:
    """Undo "Received" or "Waive"."""
    _require(user.id == payment.tutor_id, "Only the tutor can change this.")
    _require(payment.status in ("paid", "waived"), "This payment is already outstanding.")
    _require(payment.method == "manual", "Card payments are changed with a refund.")
    payment.status = "client_reported" if payment.reported_at else "unpaid"
    payment.confirmed_at = None
    db.session.commit()


def waive(payment: Payment, user: User) -> None:
    _require(user.id == payment.tutor_id, "Only the tutor can waive a payment.")
    _require(payment.status in OUTSTANDING, "This payment isn't outstanding.")
    payment.status = "waived"
    db.session.commit()


def send_reminder(payment: Payment, user: User, now: datetime | None = None) -> None:
    """Only when the tutor taps it, and at most once a day per payment."""
    now = now or utcnow()
    _require(user.id == payment.tutor_id, "Only the tutor can send a reminder.")
    _require(payment.status in OUTSTANDING, "This payment isn't outstanding.")
    _require(
        payment.reminded_at is None or now - payment.reminded_at >= REMINDER_GAP,
        "You already sent a reminder in the last day.",
    )
    payment.reminded_at = now
    db.session.commit()
    session, tutor, payer = payment.session, payment.tutor, payment.payer
    local = utc_to_local(session.starts_at, payer.timezone)
    lines = [
        f"Hi {payer.first_name},",
        "",
        f"{tutor.display_name} sent a friendly reminder about the payment for "
        f"{session.subject} on {local:%a, %b} {local.day}: "
        f"{format_cents_prose(payment.amount_cents)}.",
        "",
        "Ways to pay:",
    ]
    for option in pay_options(tutor, payment.amount_cents, session.subject):
        lines.append(f"- {option['label']}: {option['link'] or option['handle']}")
    lines += [
        "",
        f"Already paid? Let them know: {external_url('sessions.detail', session_id=session.id)}",
    ]
    send_email(payer.email, f"Payment reminder from {tutor.display_name}", "\n".join(lines))
    track("payment.reminder_sent", user_id=user.id)


# --- Balances and earnings --------------------------------------------------------------


def balance(tutor_id: int, client_id: int) -> int:
    return db.session.scalar(
        db.select(func.coalesce(func.sum(Payment.amount_cents), 0)).where(
            Payment.tutor_id == tutor_id,
            Payment.payer_id == client_id,
            Payment.status.in_(OUTSTANDING),
        )
    )


def outstanding_for_payer(user: User) -> list[Payment]:
    return [
        p
        for p in db.session.scalars(
            db.select(Payment)
            .where(Payment.payer_id == user.id, Payment.status.in_(OUTSTANDING))
            .order_by(Payment.created_at)
        )
        if p.tutor.tutor_profile and p.tutor.tutor_profile.payment_mode != "free"
    ]


def outstanding_for_tutor(user: User) -> list[Payment]:
    return list(
        db.session.scalars(
            db.select(Payment)
            .where(Payment.tutor_id == user.id, Payment.status.in_(OUTSTANDING))
            .order_by(Payment.created_at)
        )
    )


def _period_starts(today: date) -> dict[str, date | None]:
    return {
        "week": today - timedelta(days=today.weekday()),
        "month": today.replace(day=1),
        "year": today.replace(month=1, day=1),
        "all": None,
    }


def earnings(tutor: User, now: datetime | None = None) -> dict[str, dict[str, int]]:
    """Collected and outstanding cents for this week, month, year, and all time,
    by the date of the session in the tutor's time zone."""
    today = utc_to_local(now or utcnow(), tutor.timezone).date()
    starts = _period_starts(today)
    totals = {key: {"collected": 0, "outstanding": 0} for key in starts}
    rows = db.session.execute(
        db.select(Payment.amount_cents, Payment.status, TutoringSession.starts_at)
        .join(TutoringSession, TutoringSession.id == Payment.session_id)
        .where(Payment.tutor_id == tutor.id)
    )
    for amount, status, starts_at in rows:
        if status == "paid":
            bucket = "collected"
        elif status in OUTSTANDING:
            bucket = "outstanding"
        else:
            continue
        day = utc_to_local(starts_at, tutor.timezone).date()
        for key, start in starts.items():
            if start is None or start <= day <= today:
                totals[key][bucket] += amount
    return totals


def hours(tutor: User, now: datetime | None = None) -> dict[str, float]:
    """Hours of completed sessions, for free (volunteer) mode."""
    today = utc_to_local(now or utcnow(), tutor.timezone).date()
    starts = _period_starts(today)
    totals = {key: 0 for key in starts}
    rows = db.session.execute(
        db.select(TutoringSession.starts_at, TutoringSession.ends_at).where(
            TutoringSession.tutor_id == tutor.id, TutoringSession.status == "completed"
        )
    )
    for starts_at, ends_at in rows:
        minutes = int((ends_at - starts_at).total_seconds() // 60)
        day = utc_to_local(starts_at, tutor.timezone).date()
        for key, start in starts.items():
            if start is None or start <= day <= today:
                totals[key] += minutes
    return {key: round(minutes / 60, 2) for key, minutes in totals.items()}


def format_hours(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{text} hour" if value == 1 else f"{text} hours"
