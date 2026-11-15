"""Tutor profiles: creating them, their public address, subjects, and setup progress."""

import re
import unicodedata

from sqlalchemy import func

from app.extensions import db
from app.models import Subject, TutorProfile, TutorSubject, User
from app.services.events import track
from app.utils.timeutil import utcnow

SETUP_STEPS = ("subjects", "where", "payment", "profile")
MAX_SUBJECTS = 12


def _slug_part(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def make_slug(user: User) -> str:
    """A profile address like "avery-d". It never contains the full last name."""
    base = "-".join(p for p in (_slug_part(user.first_name), _slug_part(user.last_name)[:1]) if p)
    base = (base or "tutor")[:50]
    slug, number = base, 2
    while db.session.scalar(db.select(TutorProfile.user_id).filter_by(slug=slug)) is not None:
        slug = f"{base}-{number}"
        number += 1
    return slug


def get_or_create_profile(user: User) -> TutorProfile:
    if user.tutor_profile is not None:
        return user.tutor_profile
    profile = TutorProfile(
        user=user,
        slug=make_slug(user),
        # Adults are listed by default and can turn it off. Under 18: never (D4).
        listed_in_search=user.is_adult(),
        offers_online=True,
        offers_in_person=False,
        setup_steps=[],
    )
    db.session.add(profile)
    db.session.commit()
    return profile


def clean_subject_name(name: str) -> str:
    return " ".join(name.split())[:80]


def find_or_create_subject(name: str) -> Subject:
    cleaned = clean_subject_name(name)
    subject = db.session.scalar(
        db.select(Subject).where(func.lower(Subject.name) == cleaned.lower())
    )
    if subject is None:
        subject = Subject(name=cleaned)
        db.session.add(subject)
        db.session.flush()
    return subject


def add_subject(profile: TutorProfile, name: str, level: str | None) -> TutorSubject | None:
    """Add a subject. Returns None if they already teach it or have the maximum."""
    if not clean_subject_name(name) or len(profile.subjects) >= MAX_SUBJECTS:
        return None
    subject = find_or_create_subject(name)
    if any(ts.subject_id == subject.id for ts in profile.subjects):
        return None
    entry = TutorSubject(subject=subject, level=(" ".join((level or "").split())[:40] or None))
    profile.subjects.append(entry)
    return entry


def subject_suggestions() -> list[str]:
    """Names other tutors already use, for the suggestions list."""
    common = ["Algebra", "Biology", "Chemistry", "English", "Latin", "Physics", "Spanish"]
    used = db.session.scalars(db.select(Subject.name).order_by(Subject.name).limit(200)).all()
    return sorted(set(common) | set(used), key=str.lower)


def mark_step(profile: TutorProfile, step: str) -> None:
    done = list(profile.setup_steps or [])
    if step not in done:
        done.append(step)
        profile.setup_steps = done


def next_setup_step(profile: TutorProfile) -> str | None:
    done = set(profile.setup_steps or [])
    for step in SETUP_STEPS:
        if step not in done:
            return step
    return None


def finish_setup(profile: TutorProfile) -> None:
    if profile.setup_completed_at is None:
        profile.setup_completed_at = utcnow()
        track("tutor.setup_completed", user_id=profile.user_id)
    db.session.commit()


def checklist(profile: TutorProfile) -> list[tuple[str, bool]]:
    """What's left to make the profile useful. Shown until everything is done."""
    from app.services.availability import rules_for

    return [
        ("Add a subject", bool(profile.subjects)),
        ("Set your open times", bool(rules_for(profile.user_id))),
        ("Choose how clients pay you", "payment" in (profile.setup_steps or [])),
        ("Add a headline", bool(profile.headline)),
        ("Add a photo", bool(profile.user.photo_key)),
    ]
