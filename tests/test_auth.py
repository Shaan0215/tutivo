"""Sign up, age screen, verification, sign in, password reset (Phase 2)."""

import re
from datetime import date

import pytest
from sqlalchemy import select

from app.models import User
from app.services import tokens
from app.services.email import outbox

PASSWORD = "correct horse battery"
THIS_YEAR = date.today().year


def start_signup(client, role="student", age=16):
    return client.post(
        "/auth/signup",
        data={"role": role, "birth_month": "1", "birth_year": str(THIS_YEAR - age)},
    )


def finish_signup(client, email="sam@example.com", agree=True, **extra):
    data = {
        "first_name": "Sam",
        "last_name": "Rivera",
        "email": email,
        "password": PASSWORD,
        "timezone": "America/Chicago",
        **extra,
    }
    if agree:
        data["agree"] = "y"
    return client.post("/auth/signup/details", data=data)


def sign_up(client, email="sam@example.com", role="student", age=16):
    start_signup(client, role=role, age=age)
    return finish_signup(client, email=email)


def link_in(email_text: str) -> str:
    return re.search(r"http://localhost(/\S+)", email_text).group(1)


def make_user(db, email="ana@example.com", verified=True, **extra):
    from app.utils.timeutil import utcnow

    user = User(
        email=email,
        role=extra.pop("role", "tutor"),
        first_name="Ana",
        last_name="Lopez",
        timezone="America/New_York",
        birth_month=1,
        birth_year=extra.pop("birth_year", 1990),
        email_verified_at=utcnow() if verified else None,
        **extra,
    )
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user


def sign_in(client, email="ana@example.com", password=PASSWORD, **extra):
    return client.post("/auth/login", data={"email": email, "password": password, **extra})


# --- Sign up -------------------------------------------------------------


def test_signup_creates_unverified_account_and_sends_link(client, db):
    response = sign_up(client)
    assert response.status_code == 302 and "/auth/check-email" in response.location
    user = db.session.scalar(select(User))
    assert user.email == "sam@example.com"
    assert user.role == "student"
    assert user.timezone == "America/Chicago"
    assert (user.birth_month, user.birth_year) == (1, THIS_YEAR - 16)
    assert user.email_verified_at is None
    assert user.accepted_terms_version and user.accepted_terms_at
    assert PASSWORD not in user.password_hash
    assert outbox()[-1].to == "sam@example.com"
    assert "/auth/verify/" in outbox()[-1].text


def test_signup_page_has_no_defaults_for_age(client):
    page = client.get("/auth/signup").get_data(as_text=True)
    assert "selected" not in page
    assert "checked" not in page


def test_consent_box_is_unchecked_and_required(client, db):
    start_signup(client)
    page = client.get("/auth/signup/details").get_data(as_text=True)
    assert 'name="agree"' in page and "checked" not in page
    response = finish_signup(client, agree=False)
    assert response.status_code == 400
    assert db.session.scalar(select(User)) is None


def test_existing_email_gets_same_response_and_a_notice(client, db):
    make_user(db, email="sam@example.com")
    outbox().clear()
    response = sign_up(client, email="SAM@example.com")
    assert response.status_code == 302 and "/auth/check-email" in response.location
    assert len(db.session.scalars(select(User)).all()) == 1
    assert "already have one" in outbox()[-1].text


def test_short_password_rejected(client, db):
    start_signup(client)
    response = finish_signup(client, password="short")
    assert response.status_code == 400
    assert b"Use 10 to 128 characters." in response.data


def test_long_pasted_password_allowed(client, db):
    start_signup(client)
    finish_signup(client, password="p" * 128)
    assert db.session.scalar(select(User)) is not None


def test_details_step_needs_the_first_step(client):
    response = client.get("/auth/signup/details")
    assert response.status_code == 302 and response.location.endswith("/auth/signup")


def test_invalid_timezone_falls_back_to_default(client, db):
    start_signup(client)
    finish_signup(client, timezone="Mars/Base")
    assert db.session.scalar(select(User)).timezone == "America/New_York"


# --- Age screen -----------------------------------------------------------


def test_under_13_is_blocked_and_nothing_is_stored(client, db):
    response = start_signup(client, age=11)
    assert response.status_code == 403
    assert b"accounts are for people 13 and older" in response.data
    assert db.session.scalar(select(User)) is None
    with client.session_transaction() as session:
        assert "signup" not in session


def test_under_13_cannot_retry_with_a_different_age(client, db):
    start_signup(client, age=11)
    retry = start_signup(client, age=30)
    assert retry.status_code == 403
    assert client.get("/auth/signup/details").status_code == 403


@pytest.mark.parametrize("age", [13, 17])
def test_teens_can_sign_up_as_tutor_or_student(client, db, age):
    response = start_signup(client, role="tutor", age=age + 1)
    assert response.status_code == 302


def test_parent_must_be_18(client, db):
    response = start_signup(client, role="parent", age=17)
    assert response.status_code == 400
    assert b"Parent accounts are for people 18 and older." in response.data
    assert start_signup(client, role="parent", age=40).status_code == 302


def test_sponsor_and_admin_cannot_sign_up_on_the_web(client):
    for role in ("sponsor", "admin"):
        assert start_signup(client, role=role, age=40).status_code == 400


# --- Email verification ---------------------------------------------------


def test_verification_link_confirms_and_signs_in_once(client, db):
    sign_up(client)
    link = link_in(outbox()[-1].text)
    response = client.get(link)
    assert response.status_code == 302
    user = db.session.scalar(select(User))
    assert user.email_verified_at is not None
    assert client.get("/account").status_code == 200
    # A second use doesn't sign anyone in.
    client.post("/auth/logout")
    client.get(link)
    assert client.get("/account").status_code == 302


def test_bad_verification_link(client):
    response = client.get("/auth/verify/not-a-real-token")
    assert response.status_code == 302 and "/auth/login" in response.location


def test_unverified_user_can_sign_in_and_resend(client, db):
    make_user(db, verified=False)
    assert sign_in(client).status_code == 302
    page = client.get("/account").get_data(as_text=True)
    assert "Confirm your email" in page
    outbox().clear()
    client.post("/account/resend-verification")
    assert "/auth/verify/" in outbox()[-1].text


# --- Sign in and out ------------------------------------------------------


def test_sign_in_and_out(client, db):
    make_user(db)
    response = sign_in(client)
    assert response.status_code == 302
    assert client.get("/account").status_code == 200
    client.post("/auth/logout")
    assert client.get("/account").status_code == 302


def test_sign_in_is_case_insensitive(client, db):
    make_user(db)
    assert sign_in(client, email="  ANA@Example.com ").status_code == 302


@pytest.mark.parametrize(
    "email, password", [("ana@example.com", "wrong password"), ("nobody@example.com", PASSWORD)]
)
def test_wrong_details_get_one_generic_message(client, db, email, password):
    make_user(db)
    response = sign_in(client, email=email, password=password)
    assert response.status_code == 200
    assert b"Email or password is incorrect." in response.data


def test_deactivated_user_cannot_sign_in(client, db):
    from app.utils.timeutil import utcnow

    make_user(db, deactivated_at=utcnow())
    assert b"Email or password is incorrect." in sign_in(client).data


def test_session_id_rotates_on_sign_in(client, db):
    make_user(db)
    with client.session_transaction() as session:
        session["planted"] = "by an attacker"
    sign_in(client)
    with client.session_transaction() as session:
        assert "planted" not in session


def test_remember_me_is_optional(client, db):
    make_user(db)
    page = client.get("/auth/login").get_data(as_text=True)
    assert 'name="remember"' in page and "checked" not in page
    sign_in(client)
    assert client.get_cookie("remember_token") is None
    client.post("/auth/logout")
    sign_in(client, remember="y")
    assert client.get_cookie("remember_token") is not None


def test_next_url_must_be_on_this_site(client, db):
    make_user(db, role="student")
    response = client.post(
        "/auth/login?next=https://evil.example.com/",
        data={"email": "ana@example.com", "password": PASSWORD},
    )
    assert response.location.endswith("/home")
    client.post("/auth/logout")
    response = client.post(
        "/auth/login?next=/account", data={"email": "ana@example.com", "password": PASSWORD}
    )
    assert response.location.endswith("/account")


@pytest.mark.parametrize(
    "target",
    ["//evil.example.com", "/\t/evil.example.com", "/\n/evil.example.com", "/\\evil", "/ /x"],
)
def test_tricky_next_urls_go_home(client, db, target):
    """Phase 7 security pass: browsers drop tabs and newlines, so "/<tab>/x"
    would have become "//x", another site."""
    make_user(db, role="student")
    response = client.post(
        "/auth/login",
        query_string={"next": target},
        data={"email": "ana@example.com", "password": PASSWORD},
    )
    assert response.status_code == 302 and response.location.endswith("/home")


def test_sign_out_also_forgets_keep_me_signed_in(client, db):
    """Signing out must delete the 30-day cookie too. Otherwise the next visit
    signs the same person straight back in (on a shared family computer, the
    next person would land in their account)."""
    make_user(db)
    sign_in(client, remember="y")
    assert client.get_cookie("remember_token") is not None
    client.post("/auth/logout")
    assert client.get_cookie("remember_token") is None
    response = client.get("/home")
    assert response.status_code == 302 and "/auth/login" in response.location


def test_logout_needs_post(client, db):
    make_user(db)
    sign_in(client)
    assert client.get("/auth/logout").status_code == 405


# --- Password reset -------------------------------------------------------


def test_forgot_password_same_response_either_way(client, db):
    make_user(db)
    outbox().clear()
    known = client.post("/auth/forgot", data={"email": "ana@example.com"})
    unknown = client.post("/auth/forgot", data={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.data.replace(b"ana", b"X") == unknown.data.replace(b"nobody", b"X")
    assert [m.to for m in outbox()] == ["ana@example.com"]


def test_reset_link_works_once(client, db):
    user = make_user(db)
    client.post("/auth/forgot", data={"email": "ana@example.com"})
    link = link_in(outbox()[-1].text)
    response = client.post(link, data={"password": "a brand new password"})
    assert response.status_code == 302
    db.session.refresh(user)
    assert user.check_password("a brand new password")
    second = client.post(link, data={"password": "another new password"})
    assert "/auth/forgot" in second.location
    db.session.refresh(user)
    assert user.check_password("a brand new password")


def test_reset_link_expires_after_30_minutes(client, db, monkeypatch):
    user = make_user(db)
    token = tokens.make_token(tokens.RESET_PASSWORD, user)
    assert tokens.read_token(tokens.RESET_PASSWORD, token) is not None
    monkeypatch.setitem(tokens.MAX_AGE_SECONDS, tokens.RESET_PASSWORD, -1)
    assert tokens.read_token(tokens.RESET_PASSWORD, token) is None


def test_reset_link_dies_when_password_changes(client, db):
    user = make_user(db)
    token = tokens.make_token(tokens.RESET_PASSWORD, user)
    user.set_password("changed some other way")
    db.session.commit()
    assert tokens.read_token(tokens.RESET_PASSWORD, token) is None


def test_tokens_cannot_be_used_for_another_purpose(db):
    user = make_user(db)
    token = tokens.make_token(tokens.VERIFY_EMAIL, user)
    assert tokens.read_token(tokens.RESET_PASSWORD, token) is None


def test_reset_signs_out_other_devices(app, db):
    make_user(db)
    phone, laptop = app.test_client(), app.test_client()
    sign_in(phone)
    laptop.post("/auth/forgot", data={"email": "ana@example.com"})
    laptop.post(link_in(outbox()[-1].text), data={"password": "a brand new password"})
    assert phone.get("/account").status_code == 302
