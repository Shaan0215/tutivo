"""Account settings, sign out everywhere, and authorization helpers (Phase 2)."""

import pytest
from werkzeug.exceptions import NotFound

from app.authz import get_or_404, role_required
from app.models import TutorProfile, User
from app.services.email import outbox
from tests.test_auth import PASSWORD, link_in, make_user, sign_in


@pytest.fixture
def signed_in(client, db):
    user = make_user(db)
    sign_in(client)
    outbox().clear()
    return user


def test_settings_needs_sign_in(client):
    response = client.get("/account")
    assert response.status_code == 302 and "/auth/login" in response.location


def test_update_profile(client, db, signed_in):
    response = client.post(
        "/account/profile",
        data={"first_name": " Ana Maria ", "last_name": "Lopez", "timezone": "Europe/Madrid"},
    )
    assert response.status_code == 302
    db.session.refresh(signed_in)
    assert (signed_in.first_name, signed_in.timezone) == ("Ana Maria", "Europe/Madrid")


def test_profile_rejects_unknown_timezone_and_long_names(client, db, signed_in):
    bad_zone = {"first_name": "Ana", "last_name": "Lopez", "timezone": "Mars/Base"}
    assert client.post("/account/profile", data=bad_zone).status_code == 400
    long_name = {"first_name": "A" * 51, "last_name": "Lopez", "timezone": "UTC"}
    assert client.post("/account/profile", data=long_name).status_code == 400


def test_change_password_needs_current_password(client, db, signed_in):
    response = client.post(
        "/account/password",
        data={"current_password": "wrong one", "new_password": "a brand new password"},
    )
    assert response.status_code == 400
    db.session.refresh(signed_in)
    assert signed_in.check_password(PASSWORD)


def test_change_password_signs_out_others_and_emails(app, client, db, signed_in):
    other_device = app.test_client()
    sign_in(other_device)
    outbox().clear()
    response = client.post(
        "/account/password",
        data={"current_password": PASSWORD, "new_password": "a brand new password"},
    )
    assert response.status_code == 302
    assert client.get("/account").status_code == 200
    assert other_device.get("/account").status_code == 302
    assert outbox()[-1].to == "ana@example.com"
    assert "password was just changed" in outbox()[-1].text


def test_change_email_flow(client, db, signed_in):
    response = client.post(
        "/account/email",
        data={"new_email": "new@example.com", "current_password": PASSWORD},
    )
    assert response.status_code == 302
    sent = {m.to: m for m in outbox()}
    assert set(sent) == {"new@example.com", "ana@example.com"}
    db.session.refresh(signed_in)
    assert signed_in.email == "ana@example.com"  # unchanged until confirmed
    client.get(link_in(sent["new@example.com"].text))
    db.session.refresh(signed_in)
    assert signed_in.email == "new@example.com"
    # Changing the email signs out every session.
    assert client.get("/account").status_code == 302


def test_change_email_needs_current_password(client, db, signed_in):
    response = client.post(
        "/account/email", data={"new_email": "new@example.com", "current_password": "wrong"}
    )
    assert response.status_code == 400
    assert outbox() == []


def test_change_email_to_taken_address_does_not_reveal_it(client, db, signed_in):
    make_user(db, email="taken@example.com")
    response = client.post(
        "/account/email", data={"new_email": "taken@example.com", "current_password": PASSWORD}
    )
    assert response.status_code == 302
    assert [m.to for m in outbox()] == ["ana@example.com"]


def test_sign_out_everywhere(app, client, db, signed_in):
    other_device = app.test_client()
    sign_in(other_device)
    client.post("/account/sign-out-everywhere")
    assert client.get("/account").status_code == 200
    assert other_device.get("/account").status_code == 302


def test_password_hash_never_in_pages(client, db, signed_in):
    assert signed_in.password_hash.encode() not in client.get("/account").data


# --- Authorization helpers ----------------------------------------------


def test_get_or_404_hides_other_peoples_records(app, db):
    owner = make_user(db)
    other = make_user(db, email="other@example.com")
    profile = TutorProfile(user=owner, slug="ana")
    db.session.add(profile)
    db.session.commit()

    def mine(user):
        return lambda record: record.user_id == user.id

    assert get_or_404(TutorProfile, owner.id, allowed=mine(owner)) is profile
    with pytest.raises(NotFound):
        get_or_404(TutorProfile, owner.id, allowed=mine(other))
    with pytest.raises(NotFound):
        get_or_404(TutorProfile, 9999, allowed=mine(owner))


def test_role_required_returns_404_for_other_roles(app, db):
    @app.get("/_test/tutors-only")
    @role_required("tutor")
    def tutors_only():
        return "ok"

    make_user(db, email="tutor@example.com", role="tutor")
    make_user(db, email="student@example.com", role="student")
    tutor_client, student_client = app.test_client(), app.test_client()
    sign_in(tutor_client, email="tutor@example.com")
    sign_in(student_client, email="student@example.com")
    assert tutor_client.get("/_test/tutors-only").status_code == 200
    assert student_client.get("/_test/tutors-only").status_code == 404
    assert app.test_client().get("/_test/tutors-only").status_code == 302


def test_create_admin_command(app, db):
    result = app.test_cli_runner().invoke(
        args=[
            "create-admin",
            "--email",
            "Admin@Example.com",
            "--first-name",
            "Op",
            "--last-name",
            "Erator",
            "--password",
            "a long admin password",
        ]
    )
    assert result.exit_code == 0, result.output
    admin = db.session.scalar(db.select(User).filter_by(email="admin@example.com"))
    assert admin.role == "admin" and admin.is_verified
