"""Phase 4a: tutor setup, profile page, subjects, and photos."""

import io
from datetime import date

import pytest
from PIL import Image

from app.models import TutorProfile, User
from app.services import photos
from app.services import tutors as tutor_service
from tests.test_auth import make_user, sign_in

THIS_YEAR = date.today().year


@pytest.fixture
def tutor(client, db):
    user = make_user(db, email="avery@example.com", role="tutor")
    sign_in(client, email="avery@example.com")
    return user


def image_bytes(fmt="JPEG", size=(1600, 1200), exif=True) -> bytes:
    image = Image.new("RGB", size, (200, 120, 50))
    out = io.BytesIO()
    if exif and fmt == "JPEG":
        data = Image.Exif()
        data[0x010F] = "PhoneMaker"  # camera make
        data[0x8825] = {2: (38.0, 48.0, 0.0)}  # GPS block
        image.save(out, format=fmt, exif=data)
    else:
        image.save(out, format=fmt)
    return out.getvalue()


# --- Slugs and defaults ---------------------------------------------------


def test_slug_uses_first_name_and_initial_and_stays_unique(db):
    first = make_user(db, email="a1@example.com")
    second = make_user(db, email="a2@example.com")
    assert tutor_service.get_or_create_profile(first).slug == "ana-l"
    assert tutor_service.get_or_create_profile(second).slug == "ana-l-2"


def test_slug_handles_accents_and_symbols(db):
    user = make_user(db, email="j@example.com")
    user.first_name, user.last_name = "José María", "Ñúñez"
    assert tutor_service.make_slug(user) == "jose-maria-n"


def test_adult_tutors_are_listed_by_default_teens_never(db):
    adult = make_user(db, email="adult@example.com")
    teen = make_user(db, email="teen@example.com", birth_year=THIS_YEAR - 16)
    assert tutor_service.get_or_create_profile(adult).listed_in_search is True
    teen_profile = tutor_service.get_or_create_profile(teen)
    assert teen_profile.listed_in_search is False
    assert teen_profile.offers_in_person is False


# --- Guided setup ---------------------------------------------------------


def test_new_tutor_lands_on_setup(client, db):
    make_user(db, email="new@example.com")
    response = sign_in(client, email="new@example.com")
    assert response.location.endswith("/home")
    assert client.get("/home").location.endswith("/tutor/setup")
    assert client.get("/tutor/setup").location.endswith("/tutor/setup/subjects")


def test_full_setup_in_five_taps(client, db, tutor):
    assert (
        client.post(
            "/tutor/setup/subjects", data={"subjects-0": "latin", "levels-0": "Latin I to AP"}
        ).status_code
        == 302
    )
    assert client.get("/tutor/setup").location.endswith("/tutor/setup/where")
    client.post("/tutor/setup/where", data={"offers_online": "y"})
    client.post("/tutor/setup/payment", data={"payment_mode": "free"})
    response = client.post("/tutor/setup/profile", data={"headline": "Latin tutor"})
    assert response.status_code == 302
    profile = db.session.get(TutorProfile, tutor.id)
    assert profile.setup_completed_at is not None
    assert [(s.subject.name, s.level) for s in profile.subjects] == [("latin", "Latin I to AP")]
    assert profile.payment_mode == "free" and profile.headline == "Latin tutor"
    assert client.get("/tutor/setup").location.endswith("/tutor/profile")


def test_subject_names_reuse_existing_subjects_case_insensitively(db):
    first = tutor_service.get_or_create_profile(make_user(db, email="a@example.com"))
    second = tutor_service.get_or_create_profile(make_user(db, email="b@example.com"))
    tutor_service.add_subject(first, "Latin", None)
    tutor_service.add_subject(second, "  LATIN ", "AP")
    db.session.commit()
    assert first.subjects[0].subject_id == second.subjects[0].subject_id


def test_add_another_subject_row_without_javascript(client, db, tutor):
    response = client.post("/tutor/setup/subjects", data={"subjects-0": "Latin", "add_row": "1"})
    assert response.status_code == 200
    assert b'name="subjects-1"' in response.data
    assert b'value="Latin"' in response.data  # nothing typed is lost


def test_setup_needs_a_subject_or_skip(client, db, tutor):
    assert client.post("/tutor/setup/subjects", data={"subjects-0": ""}).status_code == 400
    response = client.post("/tutor/setup/subjects", data={"skip": "1"})
    assert response.status_code == 302
    assert client.get("/tutor/setup").location.endswith("/tutor/setup/where")


def test_setup_resumes_where_it_stopped(client, db, tutor):
    client.post("/tutor/setup/subjects", data={"subjects-0": "Latin"})
    client.post("/auth/logout")
    sign_in(client, email="avery@example.com")
    assert client.get("/home").location.endswith("/tutor/setup")
    assert client.get("/tutor/setup").location.endswith("/tutor/setup/where")


def test_in_person_needs_a_city_and_one_mode_is_required(client, db, tutor):
    response = client.post("/tutor/setup/where", data={"offers_in_person": "y"})
    assert response.status_code == 400 and b"Add your city" in response.data
    response = client.post("/tutor/setup/where", data={})
    assert b"Choose online, in person, or both." in response.data


def test_zip_must_be_five_digits(client, db, tutor):
    response = client.post("/tutor/setup/where", data={"offers_online": "y", "zip": "2231"})
    assert response.status_code == 400


def test_teen_in_person_shows_safety_tips(client, db):
    make_user(db, email="teen@example.com", birth_year=THIS_YEAR - 16)
    sign_in(client, email="teen@example.com")
    page = client.get("/tutor/setup/where").get_data(as_text=True)
    assert "Before you meet anyone in person" in page


@pytest.mark.parametrize("rate, cents", [("45", 4500), ("$45.50", 4550), ("60.0", 6000)])
def test_manual_mode_saves_rate_in_cents(client, db, tutor, rate, cents):
    client.post("/tutor/setup/payment", data={"payment_mode": "manual", "rate": rate})
    assert db.session.get(TutorProfile, tutor.id).rate_cents == cents


@pytest.mark.parametrize("rate", ["", "abc", "0", "5000"])
def test_bad_rates_are_refused(client, db, tutor, rate):
    response = client.post("/tutor/setup/payment", data={"payment_mode": "manual", "rate": rate})
    assert response.status_code == 400


def test_autopay_cannot_be_chosen_yet(client, db, tutor):
    response = client.post("/tutor/setup/payment", data={"payment_mode": "autopay"})
    assert response.status_code == 400


def test_setup_is_tutors_only(client, db):
    make_user(db, email="student@example.com", role="student")
    sign_in(client, email="student@example.com")
    assert client.get("/tutor/setup").status_code == 404
    assert client.get("/tutor/profile").status_code == 404


# --- Profile management ---------------------------------------------------


def test_add_and_remove_subjects(client, db, tutor):
    client.post("/tutor/profile/subjects", data={"name": "Chemistry", "level": "High school"})
    profile = db.session.get(TutorProfile, tutor.id)
    assert [s.subject.name for s in profile.subjects] == ["Chemistry"]
    duplicate = client.post("/tutor/profile/subjects", data={"name": "chemistry"})
    assert duplicate.status_code == 400
    client.post(f"/tutor/profile/subjects/{profile.subjects[0].id}/remove")
    db.session.refresh(profile)
    assert profile.subjects == []


def test_cannot_remove_another_tutors_subject(app, client, db, tutor):
    other = make_user(db, email="other@example.com")
    other_profile = tutor_service.get_or_create_profile(other)
    entry = tutor_service.add_subject(other_profile, "Latin", None)
    db.session.commit()
    response = client.post(f"/tutor/profile/subjects/{entry.id}/remove")
    assert response.status_code == 404
    db.session.refresh(other_profile)
    assert len(other_profile.subjects) == 1


def test_bio_length_limit(client, db, tutor):
    response = client.post("/tutor/profile/details", data={"bio": "x" * 1001})
    assert response.status_code == 400


def test_teen_cannot_turn_on_search(client, db):
    teen = make_user(db, email="teen@example.com", birth_year=THIS_YEAR - 16)
    sign_in(client, email="teen@example.com")
    client.get("/tutor/profile")
    client.post("/tutor/profile/details", data={"headline": "Hi", "listed_in_search": "y"})
    assert db.session.get(TutorProfile, teen.id).listed_in_search is False


def test_policy_window_is_validated(client, db, tutor):
    assert (
        client.post("/tutor/profile/policy", data={"late_cancel_hours": "500"}).status_code == 400
    )
    client.post(
        "/tutor/profile/policy",
        data={"late_cancel_hours": "12", "cancellation_policy_text": "Cancel a day ahead."},
    )
    assert db.session.get(TutorProfile, tutor.id).late_cancel_hours == 12


# --- Public profile -------------------------------------------------------


def make_public_profile(db, birth_year=1990, **fields):
    user = make_user(db, email="pub@example.com", birth_year=birth_year)
    profile = tutor_service.get_or_create_profile(user)
    for key, value in fields.items():
        setattr(profile, key, value)
    tutor_service.add_subject(profile, "Latin", "AP")
    db.session.commit()
    return profile


def test_public_profile_shows_details_but_never_zip(client, db):
    make_public_profile(
        db,
        headline="Latin tutor",
        city="Alexandria",
        region="VA",
        zip="22312",
        payment_mode="manual",
        rate_cents=4500,
        cancellation_policy_text="Cancel a day ahead.",
    )
    page = client.get("/t/ana-l").get_data(as_text=True)
    for text in ["Ana Lopez", "Latin tutor", "Latin", "AP", "Alexandria, VA", "$45 an hour"]:
        assert text in page
    assert "Cancel a day ahead." in page
    assert "22312" not in page
    assert "noindex" not in page


def test_free_mode_shows_no_money(client, db):
    make_public_profile(db, payment_mode="free", rate_cents=4500)
    page = client.get("/t/ana-l").get_data(as_text=True)
    assert "$" not in page


def test_teen_profile_shows_last_initial_and_is_not_indexed(client, db):
    make_public_profile(db, birth_year=THIS_YEAR - 16)
    page = client.get("/t/ana-l").get_data(as_text=True)
    assert "Ana L." in page and "Lopez" not in page
    assert '<meta name="robots" content="noindex">' in page


def test_unknown_or_deactivated_profile_is_404(client, db):
    from app.utils.timeutil import utcnow

    assert client.get("/t/nobody").status_code == 404
    profile = make_public_profile(db)
    profile.user.deactivated_at = utcnow()
    db.session.commit()
    assert client.get("/t/ana-l").status_code == 404


# --- Photos ---------------------------------------------------------------


def test_photo_is_reencoded_resized_and_stripped(app):
    clean = photos.process_photo(image_bytes())
    with Image.open(io.BytesIO(clean)) as image:
        assert image.format == "WEBP"
        assert max(image.size) == 800
        assert not image.getexif()
        assert "exif" not in image.info


@pytest.mark.parametrize(
    "data, message",
    [
        (b"", "Choose a photo"),
        (b"<script>alert(1)</script>", "isn't a photo"),
        (b"\x89PNG\r\n\x1a\n" + b"0" * 100, "isn't a photo"),
        (b"x" * (5 * 1024 * 1024 + 1), "over 5 MB"),
    ],
)
def test_bad_photos_are_refused(app, data, message):
    with pytest.raises(photos.PhotoError, match=message):
        photos.process_photo(data)


def test_photo_keys_cannot_escape_the_folder():
    assert not photos.is_valid_key("../../etc/passwd")
    assert not photos.is_valid_key("abc.webp")
    assert not photos.is_valid_key("a" * 32 + ".png")
    assert photos.is_valid_key("A" * 32 + ".webp")


def test_upload_replace_and_remove_photo(client, db, tutor):
    client.post("/account/photo", data={"photo": (io.BytesIO(image_bytes()), "me.jpg")})
    db.session.refresh(tutor)
    first_key = tutor.photo_key
    assert first_key and photos.photo_path(first_key) is not None
    assert client.get(f"/media/{first_key}").mimetype == "image/webp"

    client.post("/account/photo", data={"photo": (io.BytesIO(image_bytes("PNG")), "me.png")})
    db.session.refresh(tutor)
    assert tutor.photo_key != first_key
    assert photos.photo_path(first_key) is None  # old file deleted

    client.post("/account/photo/remove")
    db.session.refresh(tutor)
    assert tutor.photo_key is None


def test_bad_upload_shows_error_and_keeps_old_photo(client, db, tutor):
    response = client.post(
        "/account/photo",
        data={"photo": (io.BytesIO(b"not an image"), "x.jpg")},
        follow_redirects=True,
    )
    assert b"isn&#39;t a photo" in response.data
    db.session.refresh(tutor)
    assert tutor.photo_key is None


def test_student_photo_is_private(app, client, db):
    student = make_user(db, email="student@example.com", role="student")
    sign_in(client, email="student@example.com")
    client.post("/account/photo", data={"photo": (io.BytesIO(image_bytes()), "me.jpg")})
    db.session.refresh(student)
    key = student.photo_key
    assert client.get(f"/media/{key}").status_code == 200  # the student themselves
    assert app.test_client().get(f"/media/{key}").status_code == 404  # anyone else


def test_tutor_photo_is_public_on_profile(app, client, db, tutor):
    client.post("/account/photo", data={"photo": (io.BytesIO(image_bytes()), "me.jpg")})
    tutor_service.get_or_create_profile(db.session.get(User, tutor.id))
    page = app.test_client().get("/t/ana-l").get_data(as_text=True)
    assert 'alt="Photo of Ana"' in page
    key = db.session.get(User, tutor.id).photo_key
    assert app.test_client().get(f"/media/{key}").status_code == 200


def test_subjects_step_prefills_saved_subjects(client, db, tutor):
    client.post(
        "/tutor/setup/subjects",
        data={"subjects-0": "Latin", "levels-0": "AP", "subjects-1": "Greek", "levels-1": ""},
    )
    page = client.get("/tutor/setup/subjects").get_data(as_text=True)
    assert 'name="subjects-0"' in page and 'value="Latin"' in page
    assert 'name="subjects-1"' in page and 'value="Greek"' in page


def test_payment_step_has_nothing_preselected(client, db, tutor):
    page = client.get("/tutor/setup/payment").get_data(as_text=True)
    assert "checked" not in page
