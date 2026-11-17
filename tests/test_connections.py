"""Phase 4b: invite links, search, requests, client lists, notes, learners."""

import io
from datetime import date

import pytest
from sqlalchemy import select

from app.models import Connection, Learner, User
from app.services import connections
from app.services import tutors as tutor_service
from app.utils.timeutil import utcnow
from tests.test_auth import finish_signup, make_user, sign_in, start_signup
from tests.test_tutor import image_bytes

THIS_YEAR = date.today().year


def make_tutor(db, email="tutor@example.com", birth_year=1990, subjects=("Latin",), **profile):
    user = make_user(db, email=email, role="tutor", birth_year=birth_year)
    user.first_name, user.last_name = "Avery", "Demo"
    tutor_profile = tutor_service.get_or_create_profile(user)
    for name in subjects:
        tutor_service.add_subject(tutor_profile, name, None)
    # Search only lists tutors who finished setup (audit stage 1, M6).
    tutor_profile.setup_completed_at = utcnow()
    for key, value in profile.items():
        setattr(tutor_profile, key, value)
    db.session.commit()
    return user


def invite_path(db, tutor) -> str:
    return f"/i/{connections.link_invite(tutor).token}"


# --- Invite links -----------------------------------------------------------


def test_invite_signup_connects_right_away(client, db):
    tutor = make_tutor(db)
    page = client.get(invite_path(db, tutor))
    assert page.status_code == 200 and b"Avery Demo invited you" in page.data
    signup_page = client.get("/auth/signup").get_data(as_text=True)
    assert 'value="tutor"' not in signup_page  # tutors aren't offered on an invite
    start_signup(client, role="student", age=16)
    response = finish_signup(client, email="sam@example.com")
    assert response.location.endswith("/auth/check-email")
    student = db.session.scalar(select(User).filter_by(email="sam@example.com"))
    connection = connections.get_connection(tutor.id, student.id)
    assert connection.status == "accepted" and connection.source == "invite"
    assert b"connected with Avery" in client.get("/auth/check-email").data


def test_existing_user_signs_in_through_invite_and_is_connected(app, db):
    tutor = make_tutor(db)
    make_user(db, email="sam@example.com", role="student")
    browser = app.test_client()
    browser.get(invite_path(db, tutor))
    sign_in(browser, email="sam@example.com")
    student = db.session.scalar(select(User).filter_by(email="sam@example.com"))
    assert connections.are_connected(tutor.id, student.id)


def test_signed_in_student_connects_with_one_tap(client, db):
    tutor = make_tutor(db)
    student = make_user(db, email="sam@example.com", role="student")
    sign_in(client, email="sam@example.com")
    path = invite_path(db, tutor)
    assert b"Connect with Avery" in client.get(path).data
    client.post(f"{path}/connect")
    assert connections.are_connected(tutor.id, student.id)


def test_invite_signup_with_existing_email_does_not_connect(client, db):
    tutor = make_tutor(db)
    other = make_user(db, email="sam@example.com", role="student")
    client.get(invite_path(db, tutor))
    start_signup(client)
    finish_signup(client, email="sam@example.com")
    assert not connections.are_connected(tutor.id, other.id)


def test_new_link_revokes_the_old_one(client, db):
    tutor = make_tutor(db)
    old = invite_path(db, tutor)
    sign_in(client, email="tutor@example.com")
    client.post("/tutor/invite/new")
    assert client.get(old).status_code == 404
    assert client.get(invite_path(db, tutor)).status_code == 200


def test_invite_tokens_are_stored_hashed_for_lookup(db):
    tutor = make_tutor(db)
    invite = connections.link_invite(tutor)
    assert invite.token_hash == connections.hash_token(invite.token)
    assert len(invite.token) >= 40  # secrets.token_urlsafe(32)


def test_bad_invite_link(client):
    assert client.get("/i/not-a-real-token").status_code == 404


def test_tutor_cannot_use_an_invite(client, db):
    tutor = make_tutor(db)
    make_tutor(db, email="other@example.com")
    sign_in(client, email="other@example.com")
    client.post(f"{invite_path(db, tutor)}/connect")
    assert db.session.scalar(select(Connection)) is None


# --- Search ----------------------------------------------------------------


@pytest.fixture
def searcher(client, db):
    user = make_user(db, email="sam@example.com", role="student")
    sign_in(client, email="sam@example.com")
    return user


def test_search_by_subject_city_and_exact_zip(client, db, searcher):
    make_tutor(db, email="a@example.com", subjects=("Latin",), city="Alexandria", zip="22312")
    make_tutor(db, email="b@example.com", subjects=("Algebra",), city="Fairfax", zip="22030")
    page = client.get("/my/find?subject=lat").get_data(as_text=True)
    assert "Latin" in page and "Algebra" not in page
    assert "1 tutor" in client.get("/my/find?city=alexandria").get_data(as_text=True)
    assert "1 tutor" in client.get("/my/find?zip=22030").get_data(as_text=True)
    assert "0 tutors" in client.get("/my/find?zip=2203").get_data(as_text=True)


def test_search_hides_teens_unlisted_and_deactivated(client, db, searcher):
    from app.utils.timeutil import utcnow

    make_tutor(db, email="teen@example.com", birth_year=THIS_YEAR - 16, listed_in_search=True)
    make_tutor(db, email="hidden@example.com", listed_in_search=False)
    gone = make_tutor(db, email="gone@example.com")
    gone.deactivated_at = utcnow()
    db.session.commit()
    assert "0 tutors" in client.get("/my/find?subject=latin").get_data(as_text=True)


def test_search_is_alphabetical(db):
    from app.services.search import search_tutors

    zed = make_tutor(db, email="z@example.com")
    zed.last_name = "Zed"
    abe = make_tutor(db, email="a@example.com")
    abe.last_name = "Abe"
    db.session.commit()
    assert [p.user.last_name for p in search_tutors("latin")] == ["Abe", "Zed"]


def test_search_is_for_students_and_parents(client, db):
    make_tutor(db)
    sign_in(client, email="tutor@example.com")
    assert client.get("/my/find").status_code == 404


def test_teen_search_can_be_switched_off(app, client, db):
    make_tutor(db)
    make_user(db, email="teen@example.com", role="student", birth_year=THIS_YEAR - 15)
    sign_in(client, email="teen@example.com")
    assert "1 tutor" in client.get("/my/find?subject=latin").get_data(as_text=True)
    app.config["TEEN_SEARCH_ENABLED"] = False
    page = client.get("/my/find?subject=latin").get_data(as_text=True)
    assert "Ask your tutor for their invite link" in page and "1 tutor" not in page


# --- Requests --------------------------------------------------------------


def test_request_accept_flow(app, client, db, searcher):
    tutor = make_tutor(db)
    assert client.get(f"/my/request/{tutor.id}").status_code == 200
    client.post(f"/my/request/{tutor.id}")
    connection = connections.get_connection(tutor.id, searcher.id)
    assert connection.status == "pending" and connection.requested_by == searcher.id

    tutor_browser = app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    assert b"Requests" in tutor_browser.get("/tutor/clients").data
    tutor_browser.post(f"/tutor/connections/{connection.id}/accept")
    db.session.refresh(connection)
    assert connection.status == "accepted"


def test_requester_cannot_accept_their_own_request(db):
    tutor = make_tutor(db)
    student = make_user(db, email="sam@example.com", role="student")
    connection = connections.request_connection(student, tutor)
    with pytest.raises(connections.ConnectError):
        connections.respond(connection, student, accept=True)


def test_student_cannot_reach_the_accept_route(client, db, searcher):
    tutor = make_tutor(db)
    connection = connections.request_connection(searcher, tutor)
    assert client.post(f"/tutor/connections/{connection.id}/accept").status_code == 404
    db.session.refresh(connection)
    assert connection.status == "pending"


def test_tutor_cannot_answer_another_tutors_request(app, db):
    tutor = make_tutor(db)
    make_tutor(db, email="other@example.com")
    student = make_user(db, email="sam@example.com", role="student")
    connection = connections.request_connection(student, tutor)
    other = app.test_client()
    sign_in(other, email="other@example.com")
    assert other.post(f"/tutor/connections/{connection.id}/accept").status_code == 404


def test_decline_then_cannot_request_again(db):
    tutor = make_tutor(db)
    student = make_user(db, email="sam@example.com", role="student")
    connection = connections.request_connection(student, tutor)
    connections.respond(connection, tutor, accept=False)
    assert "didn't accept" in connections.can_request(student, tutor)


def test_withdraw_a_request_then_send_again(client, db, searcher):
    tutor = make_tutor(db)
    connection = connections.request_connection(searcher, tutor)
    client.post(f"/my/connections/{connection.id}/end")
    assert connections.get_connection(tutor.id, searcher.id) is None
    assert connections.can_request(searcher, tutor) is None


def test_cannot_request_a_teen_tutor(db):
    teen_tutor = make_tutor(db, birth_year=THIS_YEAR - 16)
    student = make_user(db, email="sam@example.com", role="student")
    assert "invite link" in connections.can_request(student, teen_tutor)


def test_unverified_cannot_send_requests(db):
    tutor = make_tutor(db)
    student = make_user(db, email="sam@example.com", role="student", verified=False)
    assert "Confirm your email" in connections.can_request(student, tutor)


def test_teen_sees_safety_tips_before_requesting(client, db):
    tutor = make_tutor(db)
    make_user(db, email="teen@example.com", role="student", birth_year=THIS_YEAR - 15)
    sign_in(client, email="teen@example.com")
    assert b"Before you connect" in client.get(f"/my/request/{tutor.id}").data


def test_adult_does_not_see_teen_safety_tips(client, db, searcher):
    tutor = make_tutor(db)
    assert b"Before you connect" not in client.get(f"/my/request/{tutor.id}").data


def test_profile_shows_the_right_action(app, client, db, searcher):
    tutor = make_tutor(db)
    slug = tutor.tutor_profile.slug
    assert b"Request to connect" in client.get(f"/t/{slug}").data
    connections.request_connection(searcher, tutor)
    assert b"Request sent" in client.get(f"/t/{slug}").data
    assert b"Sign up to connect" in app.test_client().get(f"/t/{slug}").data


# --- Lists, notes, ending ---------------------------------------------------


def connect(db, tutor, client_user):
    invite = connections.link_invite(tutor)
    return connections.connect_via_invite(invite, client_user)


def test_lists_on_both_sides(app, client, db, searcher):
    tutor = make_tutor(db)
    connect(db, tutor, searcher)
    assert b"Avery Demo" in client.get("/my/tutors").data
    tutor_browser = app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    assert b"Ana Lopez" in tutor_browser.get("/tutor/clients").data


def test_private_notes_are_tutor_only(app, client, db, searcher):
    tutor = make_tutor(db)
    connection = connect(db, tutor, searcher)
    tutor_browser = app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    tutor_browser.post(f"/tutor/clients/{connection.id}", data={"tutor_notes": "Needs verb drills"})
    db.session.refresh(connection)
    assert connection.tutor_notes == "Needs verb drills"
    for path in ["/my/tutors", f"/t/{tutor.tutor_profile.slug}"]:
        assert b"verb drills" not in client.get(path).data
    assert client.get(f"/tutor/clients/{connection.id}").status_code == 404


def test_other_tutor_cannot_see_client_detail(app, db, searcher):
    tutor = make_tutor(db)
    connection = connect(db, tutor, searcher)
    make_tutor(db, email="other@example.com")
    other = app.test_client()
    sign_in(other, email="other@example.com")
    assert other.get(f"/tutor/clients/{connection.id}").status_code == 404


def test_either_side_can_end_a_connection(app, client, db, searcher):
    tutor = make_tutor(db)
    connection = connect(db, tutor, searcher)
    client.post(f"/my/connections/{connection.id}/end")
    db.session.refresh(connection)
    assert connection.status == "ended" and connection.ended_at
    connect(db, tutor, searcher)  # the invite reconnects
    tutor_browser = app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    tutor_browser.post(f"/tutor/clients/{connection.id}/end")
    db.session.refresh(connection)
    assert connection.status == "ended"


def test_connected_tutor_can_see_student_photo(app, client, db, searcher):
    tutor = make_tutor(db)
    client.post("/account/photo", data={"photo": (io.BytesIO(image_bytes()), "me.jpg")})
    db.session.refresh(searcher)
    tutor_browser = app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    assert tutor_browser.get(f"/media/{searcher.photo_key}").status_code == 404
    connect(db, tutor, searcher)
    assert tutor_browser.get(f"/media/{searcher.photo_key}").status_code == 200


# --- Learners ---------------------------------------------------------------


@pytest.fixture
def parent(client, db):
    user = make_user(db, email="pat@example.com", role="parent")
    sign_in(client, email="pat@example.com")
    return user


def test_parent_adds_edits_and_removes_learners(client, db, parent):
    response = client.post(
        "/my/learners", data={"first_name": "Sam", "grade_level": "5th grade", "notes": ""}
    )
    assert response.status_code == 302
    learner = db.session.scalar(select(Learner))
    assert (learner.first_name, learner.grade_level, learner.parent_id) == (
        "Sam",
        "5th grade",
        parent.id,
    )
    client.post(
        f"/my/learners/{learner.id}", data={"first_name": "Sammy", "grade_level": "6th grade"}
    )
    db.session.refresh(learner)
    assert learner.first_name == "Sammy"
    client.post(f"/my/learners/{learner.id}/remove")
    assert db.session.scalar(select(Learner)) is None


def test_learner_form_validates_grade_and_lengths(client, db, parent):
    bad_grade = {"first_name": "Sam", "grade_level": "Grade 99"}
    assert client.post("/my/learners", data=bad_grade).status_code == 400
    long_notes = {"first_name": "Sam", "grade_level": "5th grade", "notes": "x" * 501}
    assert client.post("/my/learners", data=long_notes).status_code == 400


def test_learner_notes_helper_text(client, db, parent):
    assert b"Don&#39;t include medical details or last names." in client.get("/my/learners").data


def test_learners_are_private_to_their_parent(app, client, db, parent):
    client.post("/my/learners", data={"first_name": "Sam", "grade_level": "5th grade"})
    learner = db.session.scalar(select(Learner))
    make_user(db, email="other@example.com", role="parent")
    other = app.test_client()
    sign_in(other, email="other@example.com")
    assert other.get(f"/my/learners/{learner.id}").status_code == 404
    assert other.post(f"/my/learners/{learner.id}/remove").status_code == 404


def test_learners_page_is_parents_only(client, db, searcher):
    assert client.get("/my/learners").status_code == 404


def test_connected_tutor_sees_learner_names(app, client, db, parent):
    client.post("/my/learners", data={"first_name": "Sam", "grade_level": "5th grade"})
    tutor = make_tutor(db)
    connect(db, tutor, parent)
    tutor_browser = app.test_client()
    sign_in(tutor_browser, email="tutor@example.com")
    assert b"Parent of Sam" in tutor_browser.get("/tutor/clients").data
