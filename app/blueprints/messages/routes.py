from flask import abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.blueprints.messages import bp
from app.extensions import db, limiter
from app.forms import ButtonForm
from app.models import User
from app.models.messaging import MAX_MESSAGE_LENGTH
from app.services import connections, messaging
from app.utils.timeutil import format_date, format_time, utc_to_local, utcnow

# Messages shown per "Show earlier" step in a thread, and the most at once.
PAGE = 100
MAX_SHOWN = 2000


def _other_person(user_id: int) -> User:
    other = db.session.get(User, user_id)
    if other is None or other.id == current_user.id:
        abort(404)
    # You can open a conversation with anyone you're (or were) connected with.
    # After a block or an ended connection the page says "unavailable".
    tutor_id, client_id = (
        (current_user.id, other.id) if current_user.role == "tutor" else (other.id, current_user.id)
    )
    if not (
        connections.get_connection(tutor_id, client_id)
        or messaging.find_conversation(current_user.id, other.id)
    ):
        abort(404)
    return other


def _label(moment) -> str:
    local = utc_to_local(moment, current_user.timezone)
    today = utc_to_local(utcnow(), current_user.timezone).date()
    clock = format_time(local)
    return clock if local.date() == today else f"{format_date(local)} · {clock}"


def _as_json(message) -> dict:
    # The browser inserts the body with textContent, never as HTML.
    return {
        "id": message.id,
        "body": message.body,
        "mine": message.sender_id == current_user.id,
        "time": _label(message.created_at),
    }


@bp.get("")
@login_required
def index():
    rows = messaging.inbox(current_user)
    talked_to = {row["other"].id for row in rows}
    connected = [
        c.other_party(current_user.id)
        for c in connections.connections_for(current_user, "accepted")
    ]
    return render_template(
        "messages/index.html",
        rows=rows,
        start_with=[p for p in connected if p.id not in talked_to],
        label=_label,
    )


@bp.get("/with/<int:user_id>")
@login_required
def thread(user_id):
    other = _other_person(user_id)
    conversation = messaging.find_conversation(current_user.id, other.id)
    history = []
    show_more = None
    if conversation is not None:
        show = min(max(request.args.get("show", type=int) or PAGE, PAGE), MAX_SHOWN)
        history = messaging.recent_messages(conversation, limit=show + 1)
        if len(history) > show:
            history = history[1:]
            show_more = show + PAGE if show < MAX_SHOWN else None
        messaging.mark_read(conversation, current_user)
    return render_template(
        "messages/thread.html",
        other=other,
        history=history,
        last_id=history[-1].id if history else 0,
        blocked_reason=messaging.can_message(current_user, other),
        max_length=MAX_MESSAGE_LENGTH,
        label=_label,
        button_form=ButtonForm(formdata=None),
        show_more=show_more,
    )


@bp.post("/with/<int:user_id>")
@login_required
@limiter.limit("30 per minute")
def send(user_id):
    other = _other_person(user_id)
    wants_json = request.accept_mimetypes.best == "application/json"
    if not ButtonForm().validate_on_submit():
        abort(400)
    try:
        message = messaging.send(
            current_user._get_current_object(), other, request.form.get("body", "")
        )
    except messaging.MessageError as error:
        if wants_json:
            return jsonify({"error": str(error)}), 400
        flash(str(error), "error")
        return redirect(url_for("messages.thread", user_id=other.id))
    if wants_json:
        return jsonify(_as_json(message)), 201
    return redirect(url_for("messages.thread", user_id=other.id) + f"#m{message.id}")


@bp.get("/with/<int:user_id>/poll")
@login_required
@limiter.limit("60 per minute")
def poll(user_id):
    other = _other_person(user_id)
    after = request.args.get("after", type=int) or 0
    conversation = messaging.find_conversation(current_user.id, other.id)
    if conversation is None:
        return jsonify({"messages": []})
    new = messaging.messages_after(conversation, after)
    if any(m.sender_id != current_user.id for m in new):
        messaging.mark_read(conversation, current_user)
    response = jsonify({"messages": [_as_json(m) for m in new]})
    response.headers["Cache-Control"] = "no-store"
    return response
