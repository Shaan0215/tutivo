"""Settings, read from environment variables (see .env.example).

Nothing secret is written in code. The app refuses to start with settings
that would be unsafe in production.
"""

import os
import secrets
from datetime import timedelta

ENVIRONMENTS = ("development", "test", "staging", "production")
MAIL_BACKENDS = ("console", "memory")


class ConfigError(RuntimeError):
    """A setting is missing or unsafe. The app will not start."""


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def normalize_database_url(url: str) -> str:
    """Point PostgreSQL URLs at the pg8000 driver.

    Hosts such as Render hand out URLs starting with postgres:// or
    postgresql://. SQLAlchemy needs to be told which driver to use.
    """
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+pg8000://" + url[len(prefix) :]
    return url


def load_config(env: dict[str, str] | None = None) -> dict:
    """Build the Flask config from environment variables."""
    env = os.environ if env is None else env

    environment = env.get("ENV", "development")
    if environment not in ENVIRONMENTS:
        raise ConfigError(f"ENV must be one of {', '.join(ENVIRONMENTS)}, not {environment!r}.")

    debug = _bool(env.get("DEBUG")) or _bool(env.get("FLASK_DEBUG"))
    if environment == "production" and debug:
        raise ConfigError("DEBUG must be off when ENV=production.")

    secret_key = env.get("SECRET_KEY", "")
    if not secret_key or secret_key == "change-me":
        if environment in ("staging", "production"):
            raise ConfigError(
                f"SECRET_KEY must be set to a long random value when ENV={environment}."
            )
        # Local only: a throwaway key. Everyone is signed out when the server restarts.
        secret_key = secrets.token_urlsafe(32)

    mail_backend = env.get("MAIL_BACKEND", "console")
    if mail_backend not in MAIL_BACKENDS:
        raise ConfigError(f"MAIL_BACKEND must be one of {', '.join(MAIL_BACKENDS)}.")
    if environment == "production" and mail_backend == "memory":
        raise ConfigError("MAIL_BACKEND=memory is for tests only.")

    secure_cookies = environment in ("staging", "production")

    # Who runs Tutivo, shown on the legal pages, the footer, and emails (TRUST_AND_SAFETY.md §5.4).
    business = {
        "OPERATOR_NAME": env.get("OPERATOR_NAME", "").strip(),
        "OPERATOR_STATE": env.get("OPERATOR_STATE", "").strip(),
        "SUPPORT_EMAIL": env.get("SUPPORT_EMAIL", "").strip(),
    }
    if environment == "production":
        missing = [name for name, value in business.items() if not value]
        if missing:
            raise ConfigError(
                f"{', '.join(missing)} must be set when ENV=production (the legal pages need them)."
            )

    return {
        "ENV": environment,
        "SECRET_KEY": secret_key,
        "APP_NAME": env.get("APP_NAME", "Tutivo"),
        "BASE_URL": env.get("BASE_URL", "http://localhost:8000"),
        # Relative SQLite paths are placed inside the instance/ folder.
        "SQLALCHEMY_DATABASE_URI": normalize_database_url(
            env.get("DATABASE_URL", "sqlite:///dev.db")
        ),
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True},
        "MAIL_BACKEND": mail_backend,
        "MAIL_FROM": env.get("MAIL_FROM", "Tutivo <notifications@example.com>"),
        "DEFAULT_TIMEZONE": env.get("DEFAULT_TIMEZONE", "America/New_York"),
        # Urgent reports go here (TRUST_AND_SAFETY.md §8): the operator's email.
        "OPERATOR_EMAIL": env.get("OPERATOR_EMAIL", ""),
        **business,
        # Largest request body accepted, in bytes (TRUST_AND_SAFETY.md §2).
        "MAX_CONTENT_LENGTH": 6 * 1024 * 1024,
        # Cookies (TRUST_AND_SAFETY.md §2 and §5.2).
        "SESSION_COOKIE_SECURE": secure_cookies,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "REMEMBER_COOKIE_SECURE": secure_cookies,
        "REMEMBER_COOKIE_HTTPONLY": True,
        "REMEMBER_COOKIE_SAMESITE": "Lax",
        "REMEMBER_COOKIE_DURATION": timedelta(days=30),
        "PREFERRED_URL_SCHEME": "https" if secure_cookies else "http",
        "RATELIMIT_STORAGE_URI": env.get("RATELIMIT_STORAGE_URI", "memory://"),
        "RATELIMIT_ENABLED": _bool(env.get("RATELIMIT_ENABLED"), default=True),
        # The version of the Terms and Privacy Policy people agree to at signup.
        "TERMS_VERSION": env.get("TERMS_VERSION", "draft-1"),
        # Extra image host allowed by the Content Security Policy (R2, Phase 4a).
        "IMAGE_HOST": env.get("R2_PUBLIC_URL", ""),
        # D11: may students aged 13 to 17 send requests to adult tutors found in
        # search? The owner chose yes. Set to false for invite and roster only.
        "TEEN_SEARCH_ENABLED": _bool(env.get("TEEN_SEARCH_ENABLED"), default=True),
        # The "Test site" banner on staging (Phase 3.5).
        "SHOW_TEST_BANNER": _bool(env.get("SHOW_TEST_BANNER")),
    }
