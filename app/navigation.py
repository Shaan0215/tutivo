"""The app's navigation (sidebar on desktop, tab bar on phones).

Items are added as their pages are built, so no link ever leads nowhere.
Each phase adds its own entries here (Home and Sessions in 4e, and so on).
"""

from dataclasses import dataclass

from flask import request
from flask_login import current_user

PEOPLE = ("tutor", "student", "parent")


@dataclass(frozen=True)
class NavItem:
    label: str
    icon: str
    endpoint: str
    roles: tuple[str, ...] = ("tutor", "student", "parent", "sponsor", "admin")
    # The phone tab bar has room for 5 items (DESIGN.md §5). Items with
    # in_tab_bar=False are in the desktop sidebar and linked from other pages.
    in_tab_bar: bool = True


NAV_ITEMS = [
    NavItem("Home", "home", "home.index", roles=PEOPLE),
    NavItem("Sessions", "calendar", "sessions.index", roles=PEOPLE),
    NavItem("Messages", "message", "messages.index", roles=PEOPLE),
    NavItem("Clients", "people", "tutor.clients", roles=("tutor",)),
    NavItem("Open times", "clock", "tutor.open_times", roles=("tutor",), in_tab_bar=False),
    NavItem("Earnings", "wallet", "tutor.earnings", roles=("tutor",), in_tab_bar=False),
    NavItem("Profile", "person", "tutor.profile", roles=("tutor",), in_tab_bar=False),
    NavItem("Tutors", "people", "client.tutors", roles=("student", "parent")),
    NavItem(
        "Find",
        "search",
        "client.find",
        roles=("student", "parent"),
        in_tab_bar=False,
    ),
    NavItem(
        "Payments",
        "wallet",
        "client.payments",
        roles=("student", "parent"),
        in_tab_bar=False,
    ),
    NavItem("Learners", "person", "client.learners", roles=("parent",), in_tab_bar=False),
    NavItem("Admin", "home", "admin.index", roles=("admin",)),
    NavItem("Reports", "alert", "admin.reports", roles=("admin",)),
    NavItem("Users", "people", "admin.users", roles=("admin",)),
    NavItem("Metrics", "calendar", "admin.metrics_page", roles=("admin",)),
    NavItem("Feedback", "message", "admin.feedback", roles=("admin",), in_tab_bar=False),
    NavItem("Deletions", "close", "admin.deletions", roles=("admin",), in_tab_bar=False),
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
        "tutor.earnings": ("tutor.earnings",),
        "client.tutors": ("client.tutors", "client.request"),
        "client.learners": ("client.learners", "client.edit_learner"),
        "sessions.index": ("sessions.",),
        "messages.index": ("messages.",),
        "admin.reports": ("admin.report",),
        "admin.users": ("admin.user",),
    }
    return any(endpoint.startswith(prefix) for prefix in groups.get(item.endpoint, ())) or (
        endpoint == item.endpoint
    )
