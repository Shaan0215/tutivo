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
    # The sidebar shows three groups with space between them (DESIGN.md §5):
    # "day" (today's things), "work" (the rest of the job), "you" (your account).
    group: str = "work"


NAV_ITEMS = [
    NavItem("Home", "home", "home.index", roles=PEOPLE, group="day"),
    NavItem("Sessions", "calendar", "sessions.index", roles=PEOPLE, group="day"),
    NavItem("Messages", "message", "messages.index", roles=PEOPLE, group="day"),
    NavItem("Clients", "people", "tutor.clients", roles=("tutor",)),
    NavItem("Open times", "clock", "tutor.open_times", roles=("tutor",), in_tab_bar=False),
    NavItem("Earnings", "wallet", "tutor.earnings", roles=("tutor",), in_tab_bar=False),
    NavItem("Profile", "person", "tutor.profile", roles=("tutor",), in_tab_bar=False, group="you"),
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
    NavItem("Settings", "settings", "account.settings", group="you"),
]


def nav_for_current_user() -> list[NavItem]:
    if not current_user.is_authenticated:
        return []
    return [item for item in NAV_ITEMS if current_user.role in item.roles]


def nav_counts() -> dict[str, int]:
    """Things waiting on the signed-in person, by endpoint, for the navigation.

    Each is one cheap COUNT query. Endpoints with nothing waiting are left out."""
    if not current_user.is_authenticated or current_user.role not in PEOPLE:
        return {}
    from app.services import home, messaging

    counts = {"messages.index": messaging.unread_count(current_user)}
    if current_user.role == "tutor":
        counts["home.index"] = home.requests_waiting_count(current_user)
    return {endpoint: n for endpoint, n in counts.items() if n}


def nav_count_word(item: NavItem) -> str:
    """What the count next to an item means, for screen readers ("2 new")."""
    return "new" if item.endpoint == "messages.index" else "waiting"


def nav_groups(items: list[NavItem]) -> list[list[NavItem]]:
    """The sidebar's items split into its groups, in order, skipping empty ones."""
    order = ("day", "work", "you")
    groups = [[item for item in items if item.group == name] for name in order]
    return [group for group in groups if group]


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
