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
    NavItem("Profile", "person", "tutor.profile", roles=("tutor",)),
    NavItem("Settings", "settings", "account.settings"),
]


def nav_for_current_user() -> list[NavItem]:
    if not current_user.is_authenticated:
        return []
    return [item for item in NAV_ITEMS if current_user.role in item.roles]


def is_current(item: NavItem) -> bool:
    endpoint = request.endpoint or ""
    if item.endpoint == "tutor.profile":
        return endpoint.startswith("tutor.")
    return endpoint == item.endpoint
