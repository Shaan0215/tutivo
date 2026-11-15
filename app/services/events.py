"""track(): record that something happened, for the metrics page (Phase 6).

Events hold an event name, who it was (an internal id), and a few small
values. Never personal content: no names, emails, messages, or notes.
"""

import json
import re

from app.extensions import db
from app.models import Event

MAX_PAYLOAD_CHARS = 500
_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")
_ALLOWED_TYPES = (str, int, float, bool, type(None))


def track(name: str, user_id: int | None = None, **payload) -> Event:
    """Add an event to the current database session.

    It is saved when the caller commits, together with the change it describes,
    so an event is never recorded for something that didn't happen.

        track("signup.completed", user_id=user.id, role="tutor")
    """
    if not _NAME_PATTERN.match(name):
        raise ValueError(f"Event names look like 'signup.completed', not {name!r}.")
    for key, value in payload.items():
        if not isinstance(value, _ALLOWED_TYPES):
            raise TypeError(f"Event value {key!r} must be a simple value, not {type(value)}.")
    if len(json.dumps(payload)) > MAX_PAYLOAD_CHARS:
        raise ValueError("Event payloads must stay small.")

    event = Event(name=name, user_id=user_id, payload=payload or None)
    db.session.add(event)
    return event
