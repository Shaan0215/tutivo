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
    # The color of the icon tile in the sidebar, like the tiles in iOS Settings.
    tint: str = "gray"


NAV_ITEMS = [
    NavItem("Home", "home", "home.index", roles=PEOPLE, tint="blue"),
    NavItem("Sessions", "calendar", "sessions.index", roles=PEOPLE, tint="red"),
    NavItem("Messages", "message", "messages.index", roles=PEOPLE, tint="green"),
    NavItem("Clients", "people", "tutor.clients", roles=("tutor",), tint="teal"),
    NavItem(
        "Open times", "clock", "tutor.open_times", roles=("tutor",), in_tab_bar=False, tint="indigo"
    ),
    NavItem(
        "Earnings", "wallet", "tutor.earnings", roles=("tutor",), in_tab_bar=False, tint="orange"
    ),
    NavItem(
        "Profile", "person", "tutor.profile", roles=("tutor",), in_tab_bar=False, tint="purple"
    ),
    NavItem("Tutors", "people", "client.tutors", roles=("student", "parent"), tint="teal"),
    NavItem(
        "Find",
        "search",
        "client.find",
        roles=("student", "parent"),
        in_tab_bar=False,
        tint="indigo",
    ),
    NavItem(
        "Payments",
        "wallet",
        "client.payments",
        roles=("student", "parent"),
        in_tab_bar=False,
        tint="orange",
    ),
    NavItem(
        "Learners", "person", "client.learners", roles=("parent",), in_tab_bar=False, tint="pink"
    ),
    NavItem("Admin", "home", "admin.index", roles=("admin",), tint="blue"),
    NavItem("Reports", "alert", "admin.reports", roles=("admin",), tint="red"),
    NavItem("Users", "people", "admin.users", roles=("admin",), tint="teal"),
    NavItem("Metrics", "calendar", "admin.metrics_page", roles=("admin",), tint="purple"),
    NavItem(
        "Feedback", "message", "admin.feedback", roles=("admin",), in_tab_bar=False, tint="green"
    ),
    NavItem(
        "Deletions", "close", "admin.deletions", roles=("admin",), in_tab_bar=False, tint="gray"
    ),
    NavItem("Settings", "settings", "account.settings", tint="gray"),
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
