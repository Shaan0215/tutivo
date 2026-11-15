"""Security headers and the signed-in user check (TRUST_AND_SAFETY.md §2)."""

from urllib.parse import urlsplit

from flask import Flask, request
from flask_login import current_user

from app.extensions import db, login_manager


def content_security_policy(image_host: str = "") -> str:
    """Only this site may load scripts, styles, images, and fonts.

    No inline scripts, no other companies' servers, and no framing.
    Stripe hosts are added in Phase 4h, only where needed.
    """
    images = "'self' data:" + (f" {image_host}" if image_host else "")
    return "; ".join(
        [
            "default-src 'self'",
            "script-src 'self'",
            "style-src 'self'",
            f"img-src {images}",
            "font-src 'self'",
            "connect-src 'self'",
            "object-src 'none'",
            "frame-ancestors 'none'",
            "form-action 'self'",
            "base-uri 'self'",
        ]
    )


def init_security(app: Flask) -> None:
    csp = content_security_policy(app.config.get("IMAGE_HOST", ""))
    production = app.config["ENV"] == "production"

    @app.after_request
    def set_security_headers(response):
        response.headers["Content-Security-Policy"] = csp
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["X-Frame-Options"] = "DENY"
        if production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        # Pages with someone's private details aren't kept in the browser cache.
        if current_user.is_authenticated and response.mimetype == "text/html":
            response.headers["Cache-Control"] = "no-store"
        return response


@login_manager.user_loader
def load_user(session_token: str):
    """Find the signed-in user from the session cookie.

    The cookie holds "<user id>:<session version>". Raising the version on the
    user row (sign out everywhere, password change) makes every older cookie
    stop working.
    """
    from app.models import User

    user_id, _, version = session_token.partition(":")
    if not user_id.isdigit() or not version.isdigit():
        return None
    user = db.session.get(User, int(user_id))
    if user is None or user.deactivated_at is not None:
        return None
    if user.session_version != int(version):
        return None
    return user


def is_safe_next_url(target: str | None) -> bool:
    """Only redirect to pages on this site after sign-in.

    Browsers drop tabs and newlines from web addresses, so "/<tab>/evil.com"
    would become "//evil.com", another website. Anything with a space or a
    control character is refused before the other checks.
    """
    if not target or any(ord(ch) <= 0x20 or ord(ch) == 0x7F for ch in target):
        return False
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return False
    parts = urlsplit(target)
    return not parts.scheme and not parts.netloc and request.host not in target
