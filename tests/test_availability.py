"""Phase 4c: weekly hours, days off, booking rules, and open slots across DST."""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import AvailabilityBlock, AvailabilityRule, TutorProfile
from app.services import availability
from app.services import tutors as tutor_service
from app.utils.timeutil import format_date, utc_to_local
from tests.test_auth import make_user, sign_in

NY = "America/New_York"
LONG_AGO = datetime(2026, 1, 1, tzinfo=UTC)  # "now" for tests, so notice never hides slots


@pytest.fixture
def tutor(db):
    user = make_user(db, email="tutor@example.com", role="tutor")
    profile = tutor_service.get_or_create_profile(user)
    profile.min_notice_hours = 0
    profile.buffer_minutes = 0
    db.session.commit()
    return user


def add(db, tutor, weekday, start, end):
    assert availability.add_rule(tutor.id, weekday, start, end) is None
    db.session.commit()


def local_hm(slots, tz=NY):
    return [utc_to_local(s.starts_at, tz).strftime("%a %H:%M") for s in slots]


# --- Weekly hours ------------------------------------------------------------


def test_slots_every_30_minutes_that_fit(db, tutor):
    add(db, tutor, 0, 16 * 60, 18 * 60)  # Monday 4 to 6 PM
    monday = date(2026, 1, 12)
    slots = availability.open_slots(tutor, monday, monday, 60, now=LONG_AGO)
    assert local_hm(slots) == ["Mon 16:00", "Mon 16:30", "Mon 17:00"]
    assert all(s.ends_at - s.starts_at == timedelta(hours=1) for s in slots)


def test_overlapping_hours_are_merged(db, tutor):
    add(db, tutor, 0, 16 * 60, 17 * 60)
    add(db, tutor, 0, 16 * 60 + 30, 18 * 60)
    rules = db.session.scalars(select(AvailabilityRule)).all()
    assert [(r.start_minute, r.end_minute) for r in rules] == [(960, 1080)]


@pytest.mark.parametrize("start, end", [(960, 960), (1000, 900), (960, 980), (-5, 100), (0, 1500)])
def test_bad_hours_are_refused(db, tutor, start, end):
    assert availability.add_rule(tutor.id, 0, start, end) is not None


def test_hours_until_midnight(db, tutor):
    add(db, tutor, 4, 23 * 60, 1440)  # Friday 11 PM to midnight
    friday = date(2026, 1, 16)
    assert local_hm(availability.open_slots(tutor, friday, friday, 60, now=LONG_AGO)) == [
        "Fri 23:00"
    ]


# --- Daylight saving ----------------------------------------------------------


def test_same_wall_clock_time_across_spring_forward(db, tutor):
    """Clocks jump forward Sunday, March 8, 2026. Monday 4 PM stays 4 PM."""
    add(db, tutor, 0, 16 * 60, 17 * 60)
    before = availability.open_slots(tutor, date(2026, 3, 2), date(2026, 3, 2), 60, now=LONG_AGO)
    after = availability.open_slots(tutor, date(2026, 3, 9), date(2026, 3, 9), 60, now=LONG_AGO)
    assert before[0].starts_at.hour == 21 and after[0].starts_at.hour == 20  # UTC changed
    assert local_hm(before) == ["Mon 16:00"] and local_hm(after) == ["Mon 16:00"]


def test_same_wall_clock_time_across_fall_back(db, tutor):
    """Clocks fall back Sunday, November 1, 2026."""
    add(db, tutor, 0, 16 * 60, 17 * 60)
    before = availability.open_slots(
        tutor, date(2026, 10, 26), date(2026, 10, 26), 60, now=LONG_AGO
    )
    after = availability.open_slots(tutor, date(2026, 11, 2), date(2026, 11, 2), 60, now=LONG_AGO)
    assert before[0].starts_at.hour == 20 and after[0].starts_at.hour == 21
    assert local_hm(before) == local_hm(after) == ["Mon 16:00"]


def test_skipped_hour_has_no_slots(db, tutor):
    """On March 8, 2026, 2:00 to 2:59 AM doesn't exist in New York."""
    add(db, tutor, 6, 60, 4 * 60)  # Sunday 1 to 4 AM
    slots = availability.open_slots(tutor, date(2026, 3, 8), date(2026, 3, 8), 30, now=LONG_AGO)
    assert local_hm(slots) == ["Sun 01:00", "Sun 01:30", "Sun 03:00", "Sun 03:30"]


def test_session_cannot_run_past_hours_on_spring_forward_night(db, tutor):
    add(db, tutor, 6, 60, 3 * 60)  # Sunday 1 to 3 AM
    slots = availability.open_slots(tutor, date(2026, 3, 8), date(2026, 3, 8), 60, now=LONG_AGO)
    # 1:00 + 1 hour lands at 3:00 local (the clock jumps), which is the end: allowed.
    # 1:30 + 1 hour lands at 3:30 local, past the end: not allowed.
    assert local_hm(slots) == ["Sun 01:00"]


def test_other_time_zones(db, tutor):
    tutor.timezone = "Europe/London"
    db.session.commit()
    add(db, tutor, 0, 9 * 60, 10 * 60)
    monday = date(2026, 1, 12)
    slot = availability.open_slots(tutor, monday, monday, 60, now=LONG_AGO)[0]
    assert slot.starts_at == datetime(2026, 1, 12, 9, tzinfo=UTC)


# --- Notice, days off, busy times, buffer -------------------------------------


def test_minimum_notice(db, tutor):
    add(db, tutor, 0, 16 * 60, 18 * 60)
    tutor.tutor_profile.min_notice_hours = 12
    db.session.commit()
    monday = date(2026, 1, 12)
    now = datetime(2026, 1, 12, 9, 30, tzinfo=UTC)  # 4:30 AM New York: 12h covers until 4:30 PM
    assert local_hm(availability.open_slots(tutor, monday, monday, 60, now=now)) == [
        "Mon 16:30",
        "Mon 17:00",
    ]


def test_days_off_hide_slots(db, tutor):
    add(db, tutor, 0, 16 * 60, 18 * 60)
    add(db, tutor, 1, 16 * 60, 18 * 60)
    assert availability.block_days(tutor.id, date(2026, 1, 12), date(2026, 1, 12), NY) is None
    db.session.commit()
    slots = availability.open_slots(tutor, date(2026, 1, 12), date(2026, 1, 13), 60, now=LONG_AGO)
    assert {s.split()[0] for s in local_hm(slots)} == {"Tue"}


def test_block_days_validation(db, tutor):
    assert availability.block_days(tutor.id, date(2026, 1, 13), date(2026, 1, 12), NY)
    assert availability.block_days(tutor.id, date(2026, 1, 1), date(2027, 6, 1), NY)


def test_busy_times_and_buffer(db, tutor):
    add(db, tutor, 0, 16 * 60, 19 * 60)
    tutor.tutor_profile.buffer_minutes = 15
    db.session.commit()
    monday = date(2026, 1, 12)
    booked = (
        datetime(2026, 1, 12, 22, tzinfo=UTC),
        datetime(2026, 1, 12, 23, tzinfo=UTC),
    )  # 5-6 PM
    slots = availability.open_slots(tutor, monday, monday, 60, busy=[booked], now=LONG_AGO)
    # 4:00 ends at 5:00, inside the 15-minute break before the session. 6:00 starts
    # right when it ends, inside the break after. So nothing fits.
    assert local_hm(slots) == []
    tutor.tutor_profile.buffer_minutes = 0
    db.session.commit()
    slots = availability.open_slots(tutor, monday, monday, 60, busy=[booked], now=LONG_AGO)
    assert local_hm(slots) == ["Mon 16:00", "Mon 18:00"]


# --- Pages --------------------------------------------------------------------


@pytest.fixture
def signed_in(client, tutor):
    sign_in(client, email="tutor@example.com")
    return tutor


def test_add_hours_with_forgiving_times(client, db, signed_in):
    response = client.post(
        "/tutor/open-times/hours", data={"days": ["0", "2"], "start": "4pm", "end": "6:30 PM"}
    )
    assert response.status_code == 302
    rules = db.session.scalars(select(AvailabilityRule).order_by(AvailabilityRule.weekday)).all()
    assert [(r.weekday, r.start_minute, r.end_minute) for r in rules] == [
        (0, 960, 1110),
        (2, 960, 1110),
    ]


def test_add_hours_errors_keep_what_was_typed(client, db, signed_in):
    response = client.post("/tutor/open-times/hours", data={"start": "6pm", "end": "4pm"})
    assert response.status_code == 400
    page = response.get_data(as_text=True)
    assert "Choose at least one day." in page and 'value="6pm"' in page
    response = client.post(
        "/tutor/open-times/hours", data={"days": ["0"], "start": "6pm", "end": "4pm"}
    )
    assert b"The end time must be after the start time." in response.data


def test_preset_adds_a_week_in_one_tap(client, db, signed_in):
    client.post("/tutor/open-times/preset/after-school")
    rules = db.session.scalars(select(AvailabilityRule)).all()
    assert sorted(r.weekday for r in rules) == [0, 1, 2, 3, 4]
    assert {(r.start_minute, r.end_minute) for r in rules} == {(930, 1080)}
    assert client.post("/tutor/open-times/preset/nope").status_code == 404


def test_remove_hours_only_your_own(app, client, db, signed_in):
    add(db, signed_in, 0, 960, 1080)
    rule = db.session.scalar(select(AvailabilityRule))
    other = make_user(db, email="other@example.com", role="tutor")
    tutor_service.get_or_create_profile(other)
    other_browser = app.test_client()
    sign_in(other_browser, email="other@example.com")
    assert other_browser.post(f"/tutor/open-times/rules/{rule.id}/remove").status_code == 404
    client.post(f"/tutor/open-times/rules/{rule.id}/remove")
    assert db.session.scalar(select(AvailabilityRule)) is None


def test_booking_rules_only_allow_listed_values(client, db, signed_in):
    client.post("/tutor/open-times/rules", data={"min_notice_hours": "24", "buffer_minutes": "15"})
    profile = db.session.get(TutorProfile, signed_in.id)
    assert (profile.min_notice_hours, profile.buffer_minutes) == (24, 15)
    bad = client.post(
        "/tutor/open-times/rules", data={"min_notice_hours": "7", "buffer_minutes": "0"}
    )
    assert bad.status_code == 400


def test_days_off_page_flow(client, db, signed_in):
    future = date.today() + timedelta(days=10)
    client.post("/tutor/open-times/days-off", data={"first_day": future.isoformat()})
    block = db.session.scalar(select(AvailabilityBlock))
    assert block is not None
    page = client.get("/tutor/open-times").get_data(as_text=True)
    assert format_date(future) in page
    client.post(f"/tutor/open-times/days-off/{block.id}/remove")
    assert db.session.scalar(select(AvailabilityBlock)) is None


def test_preview_shows_upcoming_open_times(client, db, signed_in):
    for day in range(7):
        add(db, signed_in, day, 10 * 60, 12 * 60)
    page = client.get("/tutor/open-times").get_data(as_text=True)
    assert "What clients will see" in page and "11:00 AM" in page


def test_checklist_includes_open_times(db, tutor):
    labels = dict(tutor_service.checklist(tutor.tutor_profile))
    assert labels["Set your open times"] is False
    add(db, tutor, 0, 960, 1080)
    assert dict(tutor_service.checklist(tutor.tutor_profile))["Set your open times"] is True
