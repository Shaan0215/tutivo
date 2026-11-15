from datetime import UTC, date, datetime, time

import pytest

from app.utils.timeutil import (
    NonexistentLocalTime,
    format_session_time,
    format_time,
    is_valid_timezone,
    local_to_utc,
    parse_time_input,
    utc_to_local,
    utcnow,
)

NY = "America/New_York"


def test_utcnow_is_aware_utc():
    assert utcnow().tzinfo is UTC


def test_valid_timezones():
    assert is_valid_timezone(NY)
    assert is_valid_timezone("Europe/London")
    assert not is_valid_timezone("Mars/Olympus_Mons")
    assert not is_valid_timezone("")


def test_local_to_utc_winter_and_summer():
    # New York is UTC-5 in winter (EST) and UTC-4 in summer (EDT).
    assert local_to_utc(date(2026, 1, 15), time(16, 0), NY) == datetime(2026, 1, 15, 21, tzinfo=UTC)
    assert local_to_utc(date(2026, 7, 15), time(16, 0), NY) == datetime(2026, 7, 15, 20, tzinfo=UTC)


def test_same_clock_time_across_spring_forward():
    # Clocks jumped forward on Sunday, March 8, 2026. 4 PM stays 4 PM local.
    before = local_to_utc(date(2026, 3, 7), time(16, 0), NY)
    after = local_to_utc(date(2026, 3, 9), time(16, 0), NY)
    assert before.hour == 21 and after.hour == 20
    assert utc_to_local(before, NY).hour == utc_to_local(after, NY).hour == 16


def test_skipped_time_raises():
    with pytest.raises(NonexistentLocalTime):
        local_to_utc(date(2026, 3, 8), time(2, 30), NY)


def test_repeated_time_uses_first_occurrence():
    # Clocks fell back on Sunday, November 1, 2026. 1:30 AM happened twice.
    moment = local_to_utc(date(2026, 11, 1), time(1, 30), NY)
    assert moment == datetime(2026, 11, 1, 5, 30, tzinfo=UTC)  # 1:30 AM EDT


def test_utc_to_local_requires_zone():
    with pytest.raises(ValueError):
        utc_to_local(datetime(2026, 1, 1, 12), NY)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("4pm", time(16, 0)),
        ("4 PM", time(16, 0)),
        ("4:00 PM", time(16, 0)),
        ("4:30p.m.", time(16, 30)),
        ("16:00", time(16, 0)),
        ("1600", time(16, 0)),
        ("  9:15 am ", time(9, 15)),
        ("12am", time(0, 0)),
        ("12pm", time(12, 0)),
        ("noon", time(12, 0)),
        ("midnight", time(0, 0)),
        ("0:00", time(0, 0)),
    ],
)
def test_parse_time_input_accepts(text, expected):
    assert parse_time_input(text) == expected


@pytest.mark.parametrize("text", ["4", "", "25:00", "13pm", "4:75 pm", "four", "4:00:00"])
def test_parse_time_input_rejects(text):
    with pytest.raises(ValueError):
        parse_time_input(text)


def test_format_time():
    assert format_time(time(16, 0)) == "4:00 PM"
    assert format_time(time(0, 5)) == "12:05 AM"
    assert format_time(time(12, 30)) == "12:30 PM"


def test_format_session_time_same_half_of_day():
    start = local_to_utc(date(2025, 11, 18), time(16, 0), NY)
    end = local_to_utc(date(2025, 11, 18), time(17, 0), NY)
    assert format_session_time(start, end, NY) == "Tue, Nov 18 · 4:00 to 5:00 PM"


def test_format_session_time_crossing_noon():
    start = local_to_utc(date(2025, 11, 18), time(11, 0), NY)
    end = local_to_utc(date(2025, 11, 18), time(12, 0), NY)
    assert format_session_time(start, end, NY) == "Tue, Nov 18 · 11:00 AM to 12:00 PM"


def test_format_session_time_shows_zone_only_when_zones_differ():
    start = local_to_utc(date(2025, 11, 18), time(16, 0), NY)
    end = local_to_utc(date(2025, 11, 18), time(17, 0), NY)
    assert format_session_time(start, end, NY, other_tz="America/Detroit").endswith("PM")
    text = format_session_time(start, end, NY, other_tz="America/Chicago")
    assert text == "Tue, Nov 18 · 4:00 to 5:00 PM EST"
