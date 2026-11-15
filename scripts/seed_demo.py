"""Fill a local database with clearly fake demo data.

    .venv/bin/python scripts/seed_demo.py

Every demo person has the last name "Demo" and an @example.com address
(a domain reserved for examples, so no real person can receive mail there).
There are no ratings, reviews, or usage numbers. Running it twice adds nothing
new. It refuses to run in production.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

DEMO_PASSWORD = "demo-password-123"

DEMO_PEOPLE = [
    # email, role, first name, birth month, birth year
    ("tutor.latin@example.com", "tutor", "Avery", 3, 1990),
    ("tutor.math@example.com", "tutor", "Morgan", 9, 1985),
    ("tutor.teen@example.com", "tutor", "Riley", 5, 2009),
    ("student.teen@example.com", "student", "Jordan", 2, 2010),
    ("student.adult@example.com", "student", "Taylor", 11, 2001),
    ("parent@example.com", "parent", "Casey", 7, 1980),
]

DEMO_TUTORS = {
    # email: (slug, headline, payment mode, rate in cents, subjects with levels)
    "tutor.latin@example.com": (
        "avery-demo",
        "Demo account: Latin tutor",
        "manual",
        4500,
        [("Latin", "Latin I to AP")],
    ),
    "tutor.math@example.com": (
        "morgan-demo",
        "Demo account: algebra and chemistry tutor",
        "manual",
        6000,
        [("Algebra", "Algebra I and II"), ("Chemistry", "High school")],
    ),
    "tutor.teen@example.com": (
        "riley-demo",
        "Demo account: volunteer peer tutor",
        "free",
        None,
        [("Latin", "Latin I")],
    ),
}


def seed(app) -> list[str]:
    from app.extensions import db
    from app.models import Subject, TutorProfile, TutorSubject, User
    from app.utils.timeutil import utcnow

    created = []
    with app.app_context():
        for email, role, first_name, month, year in DEMO_PEOPLE:
            if db.session.scalar(db.select(User).filter_by(email=email)):
                continue
            user = User(
                email=email,
                role=role,
                first_name=first_name,
                last_name="Demo",
                timezone=app.config["DEFAULT_TIMEZONE"],
                birth_month=month,
                birth_year=year,
                email_verified_at=utcnow(),
            )
            user.set_password(DEMO_PASSWORD)
            db.session.add(user)
            created.append(email)

            if email in DEMO_TUTORS:
                slug, headline, mode, rate, subjects = DEMO_TUTORS[email]
                profile = TutorProfile(
                    user=user,
                    slug=slug,
                    headline=headline,
                    bio="This is a demo profile with made-up details.",
                    payment_mode=mode,
                    rate_cents=rate,
                    city="Alexandria",
                    region="VA",
                    zip="22312",
                    listed_in_search=user.is_adult(),
                )
                db.session.add(profile)
                for name, level in subjects:
                    subject = db.session.scalar(db.select(Subject).filter_by(name=name))
                    if subject is None:
                        subject = Subject(name=name)
                        db.session.add(subject)
                    profile.subjects.append(TutorSubject(subject=subject, level=level))
        db.session.commit()
    return created


def main() -> int:
    load_dotenv()
    if os.environ.get("ENV", "development") == "production":
        print("Refusing to add demo data: ENV is production.", file=sys.stderr)
        return 1

    from app import create_app

    created = seed(create_app())
    if created:
        print(f"Added {len(created)} demo accounts. The password for each is {DEMO_PASSWORD!r}:")
        for email in created:
            print(f"  {email}")
    else:
        print("Demo accounts already exist. Nothing added.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
