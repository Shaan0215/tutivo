"""Phase 6c: legal and info pages, the footer, and business details (TRUST_AND_SAFETY.md §5)."""

import re

import pytest

from app.config import ConfigError, load_config
from app.services import legal
from app.services.email import outbox, send_email
from tests.test_auth import make_user, sign_in

BANNED = [
    "seamless",
    "empower",
    "unlock",
    "elevate",
    "supercharge",
    "revolutionize",
    "game-changer",
    "next-level",
    "cutting-edge",
    "effortless",
    "magic",
    "journey",
    "leverage",
    "robust",
    "delightful",
    "world-class",
    "all-in-one",
    "our team",
    "our offices",
]


@pytest.mark.parametrize("slug", list(legal.PAGES))
def test_every_page_renders_with_version_and_date(client, slug):
    response = client.get(f"/{slug}")
    assert response.status_code == 200
    page = legal.load(slug)
    text = response.get_data(as_text=True)
    assert f"<title>{page.title} · Tutivo</title>" in text
    assert f"Version {page.version}, effective {page.effective}" in text
    assert re.match(r"\d{4}-\d{2}-\d{2}$", page.effective)


@pytest.mark.parametrize("slug", list(legal.PAGES))
def test_pages_follow_the_copy_rules(slug):
    body = legal.load(slug).body
    assert "—" not in body, "no em dashes"
    lowered = body.lower()
    for word in BANNED:
        assert word not in lowered, word
    # Never claim checks that don't happen.
    for claim in ("verified tutor", "vetted", "background-checked", "safe and secure"):
        assert claim not in lowered, claim


def test_settings_fill_in_the_operator_details(app, client):
    app.config.update(
        OPERATOR_NAME="Alex Rivera", OPERATOR_STATE="Ohio", SUPPORT_EMAIL="help@tutivo.test"
    )
    text = client.get("/about").get_data(as_text=True)
    assert "Alex Rivera, in Ohio" in text
    assert "help@tutivo.test" in client.get("/privacy").get_data(as_text=True)
    assert "laws of Ohio" in client.get("/terms").get_data(as_text=True)
    assert "Tutivo is run by Alex Rivera." in client.get("/").get_data(as_text=True)


def test_missing_settings_show_a_visible_gap(client):
    assert "[operator name]" in client.get("/about").get_data(as_text=True)


def test_approved_pages_have_no_draft_note(client):
    assert all(not legal.load(slug).is_draft for slug in legal.PAGES)
    assert "This is a draft." not in client.get("/privacy").get_data(as_text=True)


def test_a_new_draft_says_so(client, monkeypatch):
    draft = legal._parse(
        "privacy",
        "---\ntitle: Privacy Policy\nversion: 2\neffective: 2027-01-01\nstatus: draft\n---\nNew\n",
    )
    monkeypatch.setattr(legal, "load", lambda slug: draft)
    assert "This is a draft." in client.get("/privacy").get_data(as_text=True)


def test_production_needs_the_business_details():
    base = {"ENV": "production", "SECRET_KEY": "x" * 40}
    with pytest.raises(ConfigError, match="OPERATOR_NAME"):
        load_config(base)
    config = load_config(
        {**base, "OPERATOR_NAME": "A", "OPERATOR_STATE": "Ohio", "SUPPORT_EMAIL": "s@x.test"}
    )
    assert config["OPERATOR_STATE"] == "Ohio"


def test_raw_html_in_a_page_is_not_run(app):
    page = legal._parse(
        "x", "---\ntitle: X\nversion: 1\neffective: 2026-01-01\n---\n<script>x</script>\n"
    )
    assert "<script>" not in legal.render(page)


def test_unknown_placeholders_are_an_error(app):
    page = legal._parse("x", "---\ntitle: X\nversion: 1\neffective: 2026-01-01\n---\n{nope}\n")
    with pytest.raises(KeyError):
        legal.render(page)


def test_tables_scroll_and_have_different_names(client):
    text = client.get("/privacy").get_data(as_text=True)
    labels = re.findall(r'role="region" aria-label="([^"]+)"', text)
    assert len(labels) == 2 and len(set(labels)) == 2


# --- Footer and emails -------------------------------------------------------------------


def test_footer_links_everywhere(app, db, client):
    make_user(db, email="sam@example.com", role="student")
    browser = app.test_client()
    sign_in(browser, email="sam@example.com")
    for who, path in [(client, "/"), (client, "/auth/login"), (browser, "/home")]:
        text = who.get(path).get_data(as_text=True)
        for slug in legal.PAGES:
            assert f'href="/{slug}"' in text, (path, slug)
        assert "is run by" in text


def test_every_email_ends_with_who_runs_it(app):
    app.config["OPERATOR_NAME"] = "Alex Rivera"
    with app.test_request_context():
        send_email("a@example.com", "Hi", "Hello")
    assert (
        outbox()[-1]
        .text.rstrip()
        .endswith("Tutivo is run by Alex Rivera. Contact: http://localhost/contact")
    )


# --- What the pages promise matches the app ----------------------------------------------------


def test_cookie_policy_matches_the_cookies_the_app_sets(app):
    body = legal.load("cookies").body
    for name in (app.config.get("SESSION_COOKIE_NAME", "session"), "remember_token"):
        assert f"`{name}`" in body
    assert app.config.get("REMEMBER_COOKIE_NAME", "remember_token") == "remember_token"


def test_privacy_policy_names_every_outside_service():
    body = legal.load("privacy").body
    for service in ("Render", "Resend or Postmark", "Cloudflare", "Stripe"):
        assert service in body


def test_privacy_policy_covers_the_required_topics():
    body = legal.load("privacy").body.lower()
    for topic in (
        "we don't sell",
        "under 13",
        "13 to 17",
        "30 days",
        "download my data",
        "delete account",
        "backups",
        "teen's account deleted",
        "changes to this policy",
    ):
        assert topic in body, topic
