"""Every blueprint (a group of related pages), registered by create_app()."""

from app.blueprints.account import bp as account
from app.blueprints.admin import bp as admin
from app.blueprints.auth import bp as auth
from app.blueprints.client import bp as client
from app.blueprints.home import bp as home
from app.blueprints.messages import bp as messages
from app.blueprints.payments import bp as payments
from app.blueprints.programs import bp as programs
from app.blueprints.public import bp as public
from app.blueprints.sessions import bp as sessions
from app.blueprints.tutor import bp as tutor

ALL_BLUEPRINTS = [
    public,
    home,
    auth,
    tutor,
    client,
    sessions,
    messages,
    payments,
    programs,
    account,
    admin,
]
