"""Creating accounts and changing sign-in details, plus the emails they send.

Emails here are security emails: they always send and can't be turned off
(TRUST_AND_SAFETY.md §10). Designed templates arrive in Phase 5.
"""

from flask import current_app, url_for
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User
from app.services import tokens
from app.services.email import send_email
from app.services.events import track
from app.utils.timeutil import utcnow

PASSWORD_MIN = 10
PASSWORD_MAX = 128
SECURITY_FOOTER = (
    "\n\nThis is a security email about your {app} account, so it can't be turned off."
)


def _footer() -> str:
    return SECURITY_FOOTER.format(app=current_app.config["APP_NAME"])


def find_by_email(email: str) -> User | None:
    return db.session.scalar(db.select(User).filter_by(email=email.strip().lower()))


def sign_up(
    *,
    role: str,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    birth_month: int,
    birth_year: int,
    timezone: str,
) -> User | None:
    """Create an account, or tell the existing owner someone tried.

    Returns the new user, or None if the email already had an account. The
    person signing up sees the same "check your email" page either way, so the
    form never reveals who has an account.
    """
    existing = find_by_email(email)
    app_name = current_app.config["APP_NAME"]
    if existing is not None:
        send_email(
            existing.email,
            f"Someone tried to sign up with your email on {app_name}",
            f"Someone (maybe you) tried to create a {app_name} account with this email "
            f"address, but you already have one.\n\n"
            f"Sign in: {url_for('auth.login', _external=True)}\n"
            f"Forgot your password? Reset it: {url_for('auth.forgot_password', _external=True)}\n\n"
            f"If this wasn't you, you can ignore this email." + _footer(),
        )
        return None

    user = User(
        role=role,
        email=email,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        birth_month=birth_month,
        birth_year=birth_year,
        timezone=timezone,
        accepted_terms_version=current_app.config["TERMS_VERSION"],
        accepted_terms_at=utcnow(),
    )
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.flush()
    except IntegrityError:
        # The same email signed up a moment ago (two taps, two tabs). Answer
        # exactly as for an existing account.
        db.session.rollback()
        return None
    track("signup.completed", user_id=user.id, role=role)
    db.session.commit()
    send_verification_email(user)
    return user


def send_verification_email(user: User) -> None:
    app_name = current_app.config["APP_NAME"]
    link = url_for(
        "auth.verify_email",
        token=tokens.make_token(tokens.VERIFY_EMAIL, user),
        _external=True,
    )
    send_email(
        user.email,
        f"Confirm your email for {app_name}",
        f"Hi {user.first_name},\n\nConfirm your email address to finish setting up your "
        f"{app_name} account:\n\n{link}\n\nThe link works for 7 days. If you didn't sign up, "
        f"you can ignore this email." + _footer(),
    )


def mark_verified(user: User) -> None:
    if user.email_verified_at is None:
        user.email_verified_at = utcnow()
        track("email.verified", user_id=user.id)
        db.session.commit()
        # Booking requests made before confirming now go to the tutor (PLAN.md §6, Phase 2).
        from app.services.booking import release_held_requests

        release_held_requests(user)


def send_password_reset(email: str) -> None:
    """Email a reset link if the account exists. Silent either way."""
    user = find_by_email(email)
    if user is None or user.deactivated_at is not None:
        return
    app_name = current_app.config["APP_NAME"]
    link = url_for(
        "auth.reset_password",
        token=tokens.make_token(tokens.RESET_PASSWORD, user),
        _external=True,
    )
    send_email(
        user.email,
        f"Reset your {app_name} password",
        f"Hi {user.first_name},\n\nUse this link to choose a new password. It works once, "
        f"for 30 minutes:\n\n{link}\n\nIf you didn't ask for this, you can ignore this email. "
        f"Your password hasn't changed." + _footer(),
    )


def change_password(user: User, new_password: str) -> None:
    """Set a new password, sign out every other device, and tell the user."""
    user.set_password(new_password)
    user.session_version += 1
    track("password.changed", user_id=user.id)
    db.session.commit()
    send_email(
        user.email,
        f"Your {current_app.config['APP_NAME']} password was changed",
        f"Hi {user.first_name},\n\nYour password was just changed, and you were signed out "
        f"on your other devices.\n\nIf this wasn't you, reset your password now: "
        f"{url_for('auth.forgot_password', _external=True)}" + _footer(),
    )


def request_email_change(user: User, new_email: str) -> None:
    """Send a confirmation link to the new address and a notice to the old one.

    The email only changes once the link in the new inbox is opened.
    """
    app_name = current_app.config["APP_NAME"]
    new_email = new_email.strip().lower()
    if find_by_email(new_email) is None:
        link = url_for(
            "account.confirm_email_change",
            token=tokens.make_token(tokens.CHANGE_EMAIL, user, new_email=new_email),
            _external=True,
        )
        send_email(
            new_email,
            f"Confirm your new email for {app_name}",
            f"Hi {user.first_name},\n\nOpen this link to use this address for your {app_name} "
            f"account. It works for 24 hours:\n\n{link}" + _footer(),
        )
    send_email(
        user.email,
        f"A change to your {app_name} email was requested",
        f"Hi {user.first_name},\n\nSomeone signed in to your account asked to change its "
        f"email address. Nothing changes unless the new address is confirmed.\n\n"
        f"If this wasn't you, change your password now: "
        f"{url_for('auth.forgot_password', _external=True)}" + _footer(),
    )


def confirm_email_change(user: User, new_email: str) -> bool:
    """Switch to the new email. False if someone else took it meanwhile."""
    if find_by_email(new_email) is not None:
        return False
    user.email = new_email
    user.email_verified_at = utcnow()
    user.session_version += 1
    track("email.changed", user_id=user.id)
    db.session.commit()
    return True


def sign_out_everywhere(user: User) -> None:
    user.session_version += 1
    db.session.commit()
