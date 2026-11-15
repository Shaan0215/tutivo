"""Phase 6c: the data inventory check (TRUST_AND_SAFETY.md §1).

Every column the app stores is listed here with the row of the Privacy Policy
that covers it. Adding a column without listing it fails this test, which is a
reminder to update TRUST_AND_SAFETY.md §1 and content/legal/privacy.md too.

Ids, foreign keys, and created/updated times are bookkeeping and are skipped.
"""

from datetime import timedelta

import app.models  # noqa: F401  (registers every table)
from app.extensions import db
from app.models import Feedback
from app.services import connections, data_rights
from app.services.legal import load
from app.utils.timeutil import utcnow
from tests.test_booking import student as student  # noqa: F401  (fixture)
from tests.test_booking import tutor as tutor  # noqa: F401  (fixture)

# Privacy Policy rows (the first column of its "What we collect" table).
EMAIL = "Email address"
NAME = "First and last name"
PASSWORD = "Password"
BIRTH = "Birth month and year"
TIME_ZONE = "Time zone"
PHOTO = "Profile photo"
TUTOR_PROFILE = "Tutor profile"
PAY_DETAILS = "Tutor payment details"
LEARNER = "Learner first name"
SESSIONS = "Sessions"
TUTOR_NOTES = "A tutor's private notes"
PAYMENTS = "Payment records"
MESSAGES = "Messages"
SAFETY = "Reports and blocks"
FEEDBACK = "Feedback you send"
USAGE = "Records of what you did"
# Not personal information: settings, statuses, and the operator's own records.
SYSTEM = None

INVENTORY = {
    "users": {
        "email": EMAIL,
        "password_hash": PASSWORD,
        "email_verified_at": SYSTEM,
        "role": SYSTEM,
        "first_name": NAME,
        "last_name": NAME,
        "timezone": TIME_ZONE,
        "photo_key": PHOTO,
        "birth_month": BIRTH,
        "birth_year": BIRTH,
        "accepted_terms_version": SYSTEM,
        "accepted_terms_at": SYSTEM,
        "theme_preference": SYSTEM,
        "session_version": SYSTEM,
        "deactivated_at": SYSTEM,
        "deletion_requested_at": SYSTEM,
    },
    "tutor_profiles": {
        **dict.fromkeys(
            [
                "slug",
                "headline",
                "bio",
                "payment_mode",
                "rate_cents",
                "currency",
                "offers_online",
                "offers_in_person",
                "city",
                "region",
                "zip",
                "listed_in_search",
                "fixed_prices",
                "cancellation_policy_text",
                "late_cancel_hours",
                "default_meeting_link",
                "auto_confirm",
                "min_notice_hours",
                "buffer_minutes",
            ],
            TUTOR_PROFILE,
        ),
        "payment_methods": PAY_DETAILS,
        "setup_steps": SYSTEM,
        "setup_completed_at": SYSTEM,
    },
    "subjects": {"name": SYSTEM},
    "tutor_subjects": {"level": TUTOR_PROFILE},
    "availability_rules": dict.fromkeys(["weekday", "start_minute", "end_minute"], TUTOR_PROFILE),
    "availability_blocks": dict.fromkeys(["starts_at", "ends_at"], TUTOR_PROFILE),
    "connections": {
        "status": SYSTEM,
        "source": SYSTEM,
        "tutor_notes": TUTOR_NOTES,
        "responded_at": SYSTEM,
        "ended_at": SYSTEM,
    },
    "invites": {
        **dict.fromkeys(["token_hash", "token", "expires_at", "revoked_at", "accepted_at"], SYSTEM),
        # Email invites aren't built yet (Phase 5). When they are, the Privacy
        # Policy needs a row for addresses a tutor invites.
        "email": EMAIL,
    },
    "learners": dict.fromkeys(["first_name", "grade_level", "notes"], LEARNER),
    "sessions": {
        **dict.fromkeys(
            [
                "subject",
                "starts_at",
                "ends_at",
                "mode",
                "meeting_link",
                "location_note",
                "topics_requested",
                "summary",
                "cancel_reason",
                "rate_cents_snapshot",
                "price_cents",
            ],
            SESSIONS,
        ),
        **dict.fromkeys(["status", "cancelled_at", "is_late_cancel"], SYSTEM),
    },
    "reschedule_proposals": {
        "new_starts_at": SESSIONS,
        "new_ends_at": SESSIONS,
        "status": SYSTEM,
    },
    "payments": {
        "amount_cents": PAYMENTS,
        "method": PAYMENTS,
        "status": PAYMENTS,
        "reported_at": SYSTEM,
        "confirmed_at": SYSTEM,
        "reminded_at": SYSTEM,
    },
    "conversations": {"last_message_at": SYSTEM},
    "messages": {"body": MESSAGES, "read_at": SYSTEM},
    "blocks": {},
    "reports": {
        "target_type": SAFETY,
        "target_id": SAFETY,
        "category": SAFETY,
        "note": SAFETY,
        "escalated": SYSTEM,
        "status": SYSTEM,
    },
    "feedback": {"body": FEEDBACK, "page": FEEDBACK},
    "events": {"name": USAGE, "payload": USAGE},
    "audit_log": dict.fromkeys(["action", "target_type", "target_id", "details"], SYSTEM),
    "metric_snapshots": {"week_start": SYSTEM, "data": SYSTEM},
}

BOOKKEEPING = {"id", "created_at", "updated_at"}


def _stored_columns() -> dict[str, set[str]]:
    found = {}
    for table in db.metadata.tables.values():
        found[table.name] = {
            column.name
            for column in table.columns
            if column.name not in BOOKKEEPING and not column.foreign_keys
        }
    return found


def test_every_stored_column_is_in_the_inventory():
    stored = _stored_columns()
    assert set(stored) == set(INVENTORY), "a table was added or removed"
    for table, columns in stored.items():
        assert columns == set(INVENTORY[table]), table


def test_every_inventory_row_is_in_the_privacy_policy():
    body = load("privacy").body
    rows = {row for columns in INVENTORY.values() for row in columns.values() if row}
    for row in rows:
        assert f"| {row}" in body, row


def test_nothing_on_the_never_collected_list_is_stored():
    names = {c for columns in _stored_columns().values() for c in columns}
    for never in ("street_address", "address", "phone", "birth_day", "gender", "card_number"):
        assert never not in names


# --- Fixes found by the check ------------------------------------------------------------------


def test_deleting_a_client_clears_the_tutors_notes_and_their_feedback(db, tutor, student):  # noqa: F811
    connections.get_connection(tutor.id, student.id).tutor_notes = "About Sam"
    db.session.add(Feedback(user_id=student.id, body="My feedback"))
    db.session.commit()
    data_rights.request_deletion(student)
    data_rights.process_deletions(now=utcnow() + timedelta(days=15))
    assert connections.get_connection(tutor.id, student.id).tutor_notes is None
    assert db.session.scalar(db.select(Feedback)) is None
