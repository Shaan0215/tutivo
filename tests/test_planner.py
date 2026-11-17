"""Makeover stage B: the Home headline, the agenda grouping, and the open-times preview."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.models import AvailabilityRule, TutoringSession
from app.services import availability
from app.services.home import headline
from app.utils.timeutil import group_by_local_day, long_date
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)

# 3:00 PM on Tuesday, Nov 17, 2026 in New York (UTC-5).
NOW = datetime(2026, 11, 17, 20, 0, tzinfo=UTC)


@dataclass
class Item:
    starts_at: datetime


def _session(db, tutor, client, start, status="confirmed"):  # noqa: F811
    row = TutoringSession(
        tutor_id=tutor.id,
        client_id=client.id,
        subject="Latin",
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        status=status,
        requested_by=client.id,
        mode="online",
        price_cents=0,
    )
    db.session.add(row)
    db.session.commit()
    return row


def test_long_date():
    assert long_date(datetime(2026, 11, 17)) == "Tuesday, Nov 17"


def test_headline_counts_none_one_and_many(db, tutor, student):  # noqa: F811
    tutor.timezone = "America/New_York"
    db.session.commit()
    assert headline(tutor, NOW) == ("Tuesday, Nov 17", "Nothing today")
    _session(db, tutor, student, NOW + timedelta(hours=1))
    assert headline(tutor, NOW)[1] == "1 session today"
    _session(db, tutor, student, NOW - timedelta(hours=4), status="completed")
    _session(db, tutor, student, NOW + timedelta(hours=2), status="requested")  # not counted
    assert headline(tutor, NOW)[1] == "2 sessions today"


def test_headline_uses_the_local_day(db, tutor, student):  # noqa: F811
    tutor.timezone = "America/New_York"
    db.session.commit()
    # 12:30 AM Wednesday in New York is 5:30 AM UTC Wednesday: tomorrow, not today.
    _session(db, tutor, student, datetime(2026, 11, 18, 5, 30, tzinfo=UTC))
    assert headline(tutor, NOW)[1] == "Nothing today"
    # Just after local midnight, it is today.
    just_after_midnight = datetime(2026, 11, 18, 5, 1, tzinfo=UTC)
    assert headline(tutor, just_after_midnight) == ("Wednesday, Nov 18", "1 session today")


def test_agenda_groups_by_the_viewers_day_across_utc_midnight():
    # 11:30 PM Tuesday in New York is 4:30 AM Wednesday in UTC.
    late = Item(datetime(2026, 11, 18, 4, 30, tzinfo=UTC))
    early = Item(datetime(2026, 11, 17, 21, 0, tzinfo=UTC))
    next_day = Item(datetime(2026, 11, 18, 21, 0, tzinfo=UTC))
    later = Item(datetime(2026, 11, 20, 21, 0, tzinfo=UTC))
    days = group_by_local_day([early, late, next_day, later], "America/New_York", NOW)
    assert [(d.relative, d.label, len(d.items)) for d in days] == [
        ("Today", "Tue, Nov 17", 2),
        ("Tomorrow", "Wed, Nov 18", 1),
        (None, "Fri, Nov 20", 1),
    ]
    # In UTC the same late item is on Wednesday.
    utc_days = group_by_local_day([early, late], "UTC", NOW)
    assert [d.label for d in utc_days] == ["Tue, Nov 17", "Wed, Nov 18"]


def test_open_windows_cover_the_week_and_skip_days_off(db, tutor):  # noqa: F811
    tutor.timezone = "America/New_York"
    db.session.query(AvailabilityRule).filter_by(tutor_id=tutor.id).delete()
    for weekday in range(7):
        db.session.add(
            AvailabilityRule(tutor_id=tutor.id, weekday=weekday, start_minute=960, end_minute=1080)
        )
    db.session.commit()
    # Thursday off.
    availability.block_days(
        tutor.id,
        datetime(2026, 11, 19).date(),
        datetime(2026, 11, 19).date(),
        "America/New_York",
    )
    db.session.commit()
    windows = availability.open_windows(tutor, now=NOW)
    days = group_by_local_day(windows, "America/New_York", NOW)
    labels = [d.label for d in days]
    assert labels[0] == "Tue, Nov 17" and "Thu, Nov 19" not in labels
    assert len(labels) == 6  # seven days, one off
    first = windows[0]
    assert (first.ends_at - first.starts_at) == timedelta(hours=2)


def _browser(app, email):
    from tests.test_auth import sign_in

    browser = app.test_client()
    sign_in(browser, email=email)
    return browser


def test_sessions_has_one_switch_with_four_views(app, db, tutor, student):  # noqa: F811
    page = _browser(app, "tutor@example.com").get("/sessions").get_data(as_text=True)
    assert page.count('class="segmented segmented-links') == 1
    for label in ("Upcoming", "Past", "Week", "Month"):
        assert f">{label}</a>" in page


def test_tutor_with_nothing_booked_sees_their_open_times(app, db, tutor, student):  # noqa: F811
    page = _browser(app, "tutor@example.com").get("/sessions").get_data(as_text=True)
    assert "Your open times this week" in page and "Open, " in page


def test_tutor_without_open_times_is_asked_to_set_them(app, db, tutor, student):  # noqa: F811
    db.session.query(AvailabilityRule).filter_by(tutor_id=tutor.id).delete()
    db.session.commit()
    page = _browser(app, "tutor@example.com").get("/sessions").get_data(as_text=True)
    assert "Set your open times" in page and "Open, " not in page


def test_client_with_nothing_booked_sees_book_buttons(app, db, tutor, student):  # noqa: F811
    page = _browser(app, "sam@example.com").get("/sessions").get_data(as_text=True)
    assert 'aria-label="Book a session with Avery"' in page


def test_home_headline_replaces_the_greeting(app, db, tutor, student):  # noqa: F811
    page = _browser(app, "sam@example.com").get("/home").get_data(as_text=True)
    assert "Hi, " not in page and "Nothing today" in page
    assert "<title>Home · " in page
