"""The app's navigation (sidebar on desktop, tab bar on phones).

Items are added as their pages are built, so no link ever leads nowhere.
Each phase adds its own entries here (Home and Sessions in 4e, and so on).
"""

from dataclasses import dataclass

from flask import request
from flask_login import current_user


@dataclass(frozen=True)
class NavItem:
    label: str
    icon: str
    endpoint: str
    roles: tuple[str, ...] = ("tutor", "student", "parent", "sponsor", "admin")


NAV_ITEMS = [
    NavItem("Sessions", "calendar", "sessions.index", roles=("tutor", "student", "parent")),
    NavItem("Clients", "people", "tutor.clients", roles=("tutor",)),
    NavItem("Open times", "clock", "tutor.open_times", roles=("tutor",)),
    NavItem("Profile", "person", "tutor.profile", roles=("tutor",)),
    NavItem("Tutors", "people", "client.tutors", roles=("student", "parent")),
    NavItem("Find", "search", "client.find", roles=("student", "parent")),
    NavItem("Learners", "person", "client.learners", roles=("parent",)),
    NavItem("Settings", "settings", "account.settings"),
]


def nav_for_current_user() -> list[NavItem]:
    if not current_user.is_authenticated:
        return []
    return [item for item in NAV_ITEMS if current_user.role in item.roles]


def is_current(item: NavItem) -> bool:
    endpoint = request.endpoint or ""
    groups = {
        "tutor.profile": ("tutor.profile", "tutor.setup", "tutor.add_subject", "tutor.update_"),
        "tutor.clients": ("tutor.client",),
        "tutor.open_times": ("tutor.open_times",),
        "client.tutors": ("client.tutors", "client.request"),
        "client.learners": ("client.learners", "client.edit_learner"),
        "sessions.index": ("sessions.",),
    }
    return any(endpoint.startswith(prefix) for prefix in groups.get(item.endpoint, ())) or (
        endpoint == item.endpoint
    )
