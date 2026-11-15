import pytest

from app.utils.money import (
    format_cents,
    format_cents_prose,
    parse_money_to_cents,
    price_for_minutes,
)


@pytest.mark.parametrize(
    "text, cents",
    [
        ("45", 4500),
        ("$45", 4500),
        ("45.5", 4550),
        ("45.50", 4550),
        (" $ 45.05 ", 4505),
        ("1,200", 120000),
        ("$1,200.00", 120000),
        ("0", 0),
        (".5", 50),
    ],
)
def test_parse_money_accepts(text, cents):
    assert parse_money_to_cents(text) == cents


@pytest.mark.parametrize("text", ["", "$", "abc", "-5", "45.555", "4,5", "1e3", "45 dollars"])
def test_parse_money_rejects(text):
    with pytest.raises(ValueError):
        parse_money_to_cents(text)


def test_format_cents():
    assert format_cents(4500) == "$45.00"
    assert format_cents(5) == "$0.05"
    assert format_cents(123456) == "$1,234.56"
    assert format_cents(-4500) == "-$45.00"


def test_format_cents_prose():
    assert format_cents_prose(4500) == "$45"
    assert format_cents_prose(4550) == "$45.50"
    assert format_cents_prose(120000) == "$1,200"


@pytest.mark.parametrize(
    "rate, minutes, price",
    [
        (4500, 60, 4500),
        (4500, 30, 2250),
        (4500, 45, 3375),
        (5000, 45, 3750),
        (3333, 45, 2500),  # 2499.75 rounds up
        (1, 30, 1),  # half a cent rounds up
        (4500, 0, 0),
    ],
)
def test_price_for_minutes(rate, minutes, price):
    assert price_for_minutes(rate, minutes) == price


def test_price_for_minutes_rejects_negative():
    with pytest.raises(ValueError):
        price_for_minutes(-1, 60)
