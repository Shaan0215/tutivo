"""Messages between connected people (Phase 4f).

Rules (TRUST_AND_SAFETY.md §2, §4, §8):
- only two connected people can message each other,
- the sender must have confirmed their email,
- nobody can message someone who blocked them, or whom they blocked,
- 4,000 characters at most; rate limited on the route.

New messages are fetched by message id ("everything after #41"), never by
time, so messages sent in the same second are never skipped.
"""

from sqlalchemy import func

from app.extensions import db
from app.models import Conversation, Message, User
from app.models.messaging import MAX_MESSAGE_LENGTH
from app.services import connections, safety
from app.services.events import track
from app.utils.timeutil import utcnow


class MessageError(ValueError):
    """Why a message can't be sent, in words to show the person."""


def can_message(sender: User, recipient: User) -> str | None:
    """None if allowed, otherwise the reason. Blocks read as "unavailable"."""
    if not recipient.is_available or safety.is_blocked(sender.id, recipient.id):
        return "This conversation is unavailable."
    if not connections.are_connected(sender.id, recipient.id):
        return "This conversation is unavailable."
    if not sender.is_verified:
        return "Confirm your email address to send messages."
    return None


def find_conversation(user_a: int, user_b: int) -> Conversation | None:
    low, high = sorted((user_a, user_b))
    return db.session.scalar(db.select(Conversation).filter_by(user_a_id=low, user_b_id=high))


def get_or_create_conversation(user_a: int, user_b: int) -> Conversation:
    conversation = find_conversation(user_a, user_b)
    if conversation is None:
        low, high = sorted((user_a, user_b))
        conversation = Conversation(user_a_id=low, user_b_id=high)
        db.session.add(conversation)
        db.session.flush()
    return conversation


def send(sender: User, recipient: User, body: str) -> Message:
    reason = can_message(sender, recipient)
    if reason:
        raise MessageError(reason)
    text = (body or "").strip()
    if not text:
        raise MessageError("Type a message first.")
    if len(text) > MAX_MESSAGE_LENGTH:
        raise MessageError(f"Messages can be up to {MAX_MESSAGE_LENGTH:,} characters.")
    conversation = get_or_create_conversation(sender.id, recipient.id)
    message = Message(conversation_id=conversation.id, sender_id=sender.id, body=text)
    db.session.add(message)
    conversation.last_message_at = utcnow()
    db.session.flush()
    track("message.sent", user_id=sender.id)
    db.session.commit()
    return message


def messages_after(conversation: Conversation, after_id: int, limit: int = 200) -> list[Message]:
    return list(
        db.session.scalars(
            db.select(Message)
            .where(Message.conversation_id == conversation.id, Message.id > after_id)
            .order_by(Message.id)
            .limit(limit)
        )
    )


def recent_messages(conversation: Conversation, limit: int = 100) -> list[Message]:
    rows = db.session.scalars(
        db.select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.id.desc())
        .limit(limit)
    )
    return list(reversed(list(rows)))


def mark_read(conversation: Conversation, reader: User) -> None:
    unread = db.session.scalars(
        db.select(Message).where(
            Message.conversation_id == conversation.id,
            Message.sender_id != reader.id,
            Message.read_at.is_(None),
        )
    )
    now = utcnow()
    changed = False
    for message in unread:
        message.read_at = now
        changed = True
    if changed:
        db.session.commit()


def inbox(user: User) -> list[dict]:
    """Conversations, newest first, with the last message and unread count."""
    conversations = db.session.scalars(
        db.select(Conversation)
        .where((Conversation.user_a_id == user.id) | (Conversation.user_b_id == user.id))
        .where(Conversation.last_message_at.isnot(None))
        .order_by(Conversation.last_message_at.desc())
    )
    rows = []
    for conversation in conversations:
        other = conversation.other(user.id)
        if safety.is_blocked_by(user.id, other.id):
            continue
        last = db.session.scalar(
            db.select(Message)
            .filter_by(conversation_id=conversation.id)
            .order_by(Message.id.desc())
            .limit(1)
        )
        unread = db.session.scalar(
            db.select(func.count(Message.id)).where(
                Message.conversation_id == conversation.id,
                Message.sender_id != user.id,
                Message.read_at.is_(None),
            )
        )
        rows.append({"conversation": conversation, "other": other, "last": last, "unread": unread})
    return rows


def unread_count(user: User) -> int:
    """Messages waiting for this person, in one COUNT query (for the navigation).

    Skips people this person blocked, the same as the inbox does."""
    from app.models.messaging import Block

    blocked = db.select(Block.blocked_id).where(Block.blocker_id == user.id)
    return (
        db.session.scalar(
            db.select(func.count(Message.id))
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(
                (Conversation.user_a_id == user.id) | (Conversation.user_b_id == user.id),
                Message.sender_id != user.id,
                Message.read_at.is_(None),
                Message.sender_id.not_in(blocked),
            )
        )
        or 0
    )
