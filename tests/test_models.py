from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError, ProgrammingError

from app.models import Subject, TutorProfile, TutorSubject, User
from app.models.user import ADULT, TEEN, UNDER_13, age_group_for

# pg8000 reports check and foreign key violations as ProgrammingError.
REJECTED = (IntegrityError, ProgrammingError)


def make_user(db, email="a@example.com", role="tutor", birth=(1, 1990), **extra):
    user = User(
        email=email,
        role=role,
        first_name="Avery",
        last_name="Example",
        timezone="America/New_York",
        birth_month=birth[0],
        birth_year=birth[1],
        **extra,
    )
    user.set_password("long enough password")
    db.session.add(user)
    db.session.commit()
    return user


def test_email_is_stored_lowercase_and_unique(db):
    user = make_user(db, email="  Avery@Example.COM ")
    assert user.email == "avery@example.com"
    with pytest.raises(IntegrityError):
        make_user(db, email="AVERY@example.com")


def test_password_is_hashed(db):
    user = make_user(db)
    assert "long enough password" not in user.password_hash
    assert user.check_password("long enough password")
    assert not user.check_password("wrong")


def test_role_must_be_known(db):
    with pytest.raises(REJECTED):
        make_user(db, role="wizard")


def test_datetimes_come_back_as_utc(db):
    eastern = timezone(timedelta(hours=-5))
    user = make_user(db, email_verified_at=datetime(2026, 1, 1, 12, tzinfo=eastern))
    db.session.expire_all()
    loaded = db.session.get(User, user.id)
    assert loaded.email_verified_at == datetime(2026, 1, 1, 17, tzinfo=UTC)
    assert loaded.email_verified_at.tzinfo is UTC
    assert loaded.created_at.tzinfo is UTC


def test_naive_datetimes_are_refused(db):
    with pytest.raises(Exception, match="time zone"):
        make_user(db, email_verified_at=datetime(2026, 1, 1, 12))


@pytest.mark.parametrize(
    "birth, today, group",
    [
        ((6, 2013), date(2026, 7, 1), TEEN),  # turned 13 in June
        ((6, 2013), date(2026, 6, 15), UNDER_13),  # birthday month: assume not yet
        ((6, 2013), date(2026, 5, 31), UNDER_13),
        ((11, 2008), date(2026, 12, 1), ADULT),
        ((11, 2008), date(2026, 11, 14), TEEN),
        ((1, 1990), date(2026, 11, 14), ADULT),
    ],
)
def test_age_group(birth, today, group):
    assert age_group_for(birth[0], birth[1], today) == group


def test_teen_display_name_uses_last_initial(db):
    teen = make_user(db, birth=(1, date.today().year - 15))
    adult = make_user(db, email="b@example.com")
    assert teen.display_name == "Avery E."
    assert adult.display_name == "Avery Example"


def test_teen_tutor_is_never_searchable(db):
    teen = make_user(db, birth=(1, date.today().year - 15))
    adult = make_user(db, email="b@example.com")
    teen_profile = TutorProfile(user=teen, slug="teen", listed_in_search=True)
    adult_profile = TutorProfile(user=adult, slug="adult", listed_in_search=True)
    db.session.add_all([teen_profile, adult_profile])
    db.session.commit()
    assert not teen_profile.is_searchable
    assert adult_profile.is_searchable


def test_tutor_profile_defaults(db):
    profile = TutorProfile(user=make_user(db), slug="avery")
    db.session.add(profile)
    db.session.commit()
    assert profile.payment_mode == "free"
    assert profile.offers_in_person is False
    assert profile.listed_in_search is False
    assert profile.currency == "USD"


def test_tutor_subjects(db):
    profile = TutorProfile(user=make_user(db), slug="avery")
    latin = Subject(name="Latin")
    profile.subjects.append(TutorSubject(subject=latin, level="AP"))
    db.session.add(profile)
    db.session.commit()
    assert [(s.subject.name, s.level) for s in profile.subjects] == [("Latin", "AP")]
    with pytest.raises(IntegrityError):
        db.session.add(TutorSubject(tutor_id=profile.user_id, subject_id=latin.id))
        db.session.commit()


def test_foreign_keys_are_enforced(db):
    with pytest.raises(REJECTED):
        db.session.add(TutorProfile(user_id=9999, slug="nobody"))
        db.session.commit()
