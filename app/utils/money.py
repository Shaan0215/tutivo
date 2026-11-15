"""Money helpers.

Rule: money is always a whole number of cents (4500 means $45.00). Never use
floats for money: 0.1 + 0.2 isn't exactly 0.3 in floating point.
"""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

_MONEY_PATTERN = re.compile(r"^\$?\s*(\d{1,3}(,\d{3})+|\d+)?(\.\d{1,2})?$")


def parse_money_to_cents(text: str) -> int:
    """Read an amount the way people type it: "45", "$45", "45.5", "$1,200.00"."""
    cleaned = text.strip()
    if cleaned.startswith("-"):
        raise ValueError("The amount can't be negative.")
    match = _MONEY_PATTERN.match(cleaned)
    if not cleaned or not match or not (match.group(1) or match.group(3)):
        raise ValueError(f"Enter an amount like 45 or 45.50, not {cleaned!r}.")
    number = cleaned.lstrip("$").strip().replace(",", "")
    try:
        cents = Decimal(number) * 100
    except InvalidOperation as error:
        raise ValueError(f"Enter an amount like 45 or 45.50, not {cleaned!r}.") from error
    return int(cents)


def format_cents(cents: int) -> str:
    """$45.00, for lists and totals."""
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return f"{sign}${dollars:,}.{remainder:02d}"


def format_cents_prose(cents: int) -> str:
    """$45 in sentences, or $45.50 when there are cents."""
    if cents % 100 == 0:
        sign = "-" if cents < 0 else ""
        return f"{sign}${abs(cents) // 100:,}"
    return format_cents(cents)


def price_for_minutes(rate_cents_per_hour: int, minutes: int) -> int:
    """The price of a session: hourly rate × length, rounded to the nearest cent.

    Half a cent rounds up. This is the one place the price is calculated, so
    the price shown always equals the price recorded and charged.
    """
    if rate_cents_per_hour < 0 or minutes < 0:
        raise ValueError("Rate and length can't be negative.")
    exact = Decimal(rate_cents_per_hour) * Decimal(minutes) / Decimal(60)
    return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))
