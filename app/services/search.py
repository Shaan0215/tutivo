"""Finding tutors by subject, city, or ZIP code.

Only adult tutors who chose to be listed appear (D4). Results are ordered
by relevance only: subject match first, then alphabetically. There is no
paid or hidden boosting (TRUST_AND_SAFETY.md §7).
"""

from sqlalchemy import func

from app.extensions import db
from app.models import Subject, TutorProfile, TutorSubject, User

MAX_RESULTS = 50


def search_tutors(subject: str = "", city: str = "", zip_code: str = "") -> list[TutorProfile]:
    subject, city, zip_code = subject.strip()[:80], city.strip()[:80], zip_code.strip()[:10]
    query = (
        db.select(TutorProfile)
        .join(User, User.id == TutorProfile.user_id)
        .where(
            TutorProfile.listed_in_search.is_(True),
            User.deactivated_at.is_(None),
            User.deletion_requested_at.is_(None),
            User.role == "tutor",
            # Only tutors someone could actually book: setup finished, email
            # confirmed, and at least one subject.
            TutorProfile.setup_completed_at.isnot(None),
            User.email_verified_at.isnot(None),
            TutorProfile.user_id.in_(db.select(TutorSubject.tutor_id)),
        )
    )
    if subject:
        # "%" and "_" are wildcards in LIKE, so a typed "%" must match only itself.
        escaped = subject.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        matching = (
            db.select(TutorSubject.tutor_id)
            .join(Subject, Subject.id == TutorSubject.subject_id)
            .where(func.lower(Subject.name).like(pattern, escape="\\"))
        )
        query = query.where(TutorProfile.user_id.in_(matching))
    if city:
        query = query.where(func.lower(TutorProfile.city) == city.lower())
    if zip_code:
        query = query.where(TutorProfile.zip == zip_code)  # exact match only
    query = query.order_by(func.lower(User.last_name), func.lower(User.first_name))

    results = []
    for profile in db.session.scalars(query.limit(MAX_RESULTS * 2)):
        # Age is worked out from birth month and year, so it's checked here too.
        if profile.is_searchable:
            results.append(profile)
        if len(results) == MAX_RESULTS:
            break
    return results
