import calendar as pycalendar
import os
from datetime import date, datetime, timedelta

from cs50 import SQL
from flask import Flask, flash, jsonify, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from helpers import apology, login_required, role_required

app = Flask(__name__)

app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Use a fresh local database, never the old tutorhub.db (see docs/PLAN.md §4).
db = SQL(os.environ.get("DATABASE_URL", "sqlite:///instance/dev.db"))

UPLOAD_FOLDER = os.path.join("static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}


@app.after_request
def after_request(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.context_processor
def inject_user():
    if session.get("user_id"):
        rows = db.execute("SELECT * FROM users WHERE id = ?", session["user_id"])
        if rows:
            return dict(current_user=rows[0])
    return dict(current_user=None)


def compute_hours(start_time, end_time):
    fmt = "%H:%M"
    start = datetime.strptime(start_time, fmt)
    end = datetime.strptime(end_time, fmt)
    return (end - start).total_seconds() / 3600


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def welcome():
    if session.get("user_id"):
        return redirect("/home")
    return render_template("welcome.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")
        first_name = request.form.get("first_name")
        last_name = request.form.get("last_name")
        email = request.form.get("email")
        role = request.form.get("role")
        street_address = request.form.get("street_address")
        city = request.form.get("city")
        state = request.form.get("state")
        zip_code = request.form.get("zip_code")
        if not username:
            return apology("must provide username", 400)
        if not password or not confirmation:
            return apology("must provide password and confirmation", 400)
        if password != confirmation:
            return apology("passwords must match", 400)
        if role not in ("student", "tutor"):
            return apology("must choose student or tutor", 400)
        if not (
            first_name and last_name and email and street_address and city and state and zip_code
        ):
            return apology("all fields are required", 400)

        if len(db.execute("SELECT id FROM users WHERE username = ?", username)) > 0:
            return apology("username already taken", 400)
        if len(db.execute("SELECT id FROM users WHERE email = ?", email)) > 0:
            return apology("email already registered", 400)
        hash_ = generate_password_hash(password)
        new_id = db.execute(
            """
            INSERT INTO users
                (username, hash, first_name, last_name, email, role,
                 street_address, city, state, zip_code)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            username,
            hash_,
            first_name,
            last_name,
            email,
            role,
            street_address,
            city,
            state,
            zip_code,
        )

        session["user_id"] = new_id
        session["role"] = role
        session["username"] = username
        return redirect("/home")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    session.clear()

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not username or not password:
            return apology("must provide username and password", 403)

        rows = db.execute("SELECT * FROM users WHERE username = ?", username)

        if len(rows) != 1 or not check_password_hash(rows[0]["hash"], password):
            return apology("invalid username and/or password", 403)

        session["user_id"] = rows[0]["id"]
        session["role"] = rows[0]["role"]
        session["username"] = rows[0]["username"]
        return redirect("/home")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.route("/home")
@login_required
def home():
    if session["role"] == "student":
        needs_action = db.execute(
            """
            SELECT sessions.*, tutor.first_name || ' ' || tutor.last_name AS tutor_name
            FROM sessions
            JOIN users tutor ON sessions.tutor_id = tutor.id
            WHERE sessions.student_id = ? AND sessions.status = 'requested'
              AND sessions.requested_by != ?
            ORDER BY sessions.session_date, sessions.start_time
            """,
            session["user_id"],
            session["user_id"],
        )
        upcoming_sessions = db.execute(
            """
            SELECT sessions.*, tutor.first_name || ' ' || tutor.last_name AS tutor_name
            FROM sessions
            JOIN users tutor ON sessions.tutor_id = tutor.id
            WHERE sessions.student_id = ? AND sessions.status IN ('requested', 'confirmed')
            ORDER BY sessions.session_date, sessions.start_time
            """,
            session["user_id"],
        )

        completed = db.execute(
            """
            SELECT start_time, end_time, hourly_rate_snapshot, payment_status
            FROM sessions WHERE student_id = ? AND status = 'completed'
            """,
            session["user_id"],
        )
        hour_count = 0.0
        payment_due = 0.0
        for s in completed:
            hrs = compute_hours(s["start_time"], s["end_time"])
            hour_count += hrs
            if s["payment_status"] == "unpaid":
                payment_due += hrs * (s["hourly_rate_snapshot"] or 0)

        return render_template(
            "home_student.html",
            needs_action=needs_action,
            upcoming_sessions=upcoming_sessions,
            hour_count=round(hour_count, 1),
            payment_due=payment_due,
        )
    else:
        needs_action = db.execute(
            """
            SELECT sessions.*, student.first_name || ' ' || student.last_name AS student_name
            FROM sessions
            JOIN users student ON sessions.student_id = student.id
            WHERE sessions.tutor_id = ? AND sessions.status = 'requested'
              AND sessions.requested_by != ?
            ORDER BY sessions.session_date, sessions.start_time
            """,
            session["user_id"],
            session["user_id"],
        )
        upcoming_sessions = db.execute(
            """
            SELECT sessions.*, student.first_name || ' ' || student.last_name AS student_name
            FROM sessions
            JOIN users student ON sessions.student_id = student.id
            WHERE sessions.tutor_id = ? AND sessions.status IN ('requested', 'confirmed')
            ORDER BY sessions.session_date, sessions.start_time
            """,
            session["user_id"],
        )
        range_ = request.args.get("range", "week")
        today = date.today()
        if range_ == "month":
            window_start = today.replace(day=1)
            window_end = (
                date(today.year + 1, 1, 1)
                if today.month == 12
                else date(today.year, today.month + 1, 1)
            )
        else:
            range_ = "week"
            window_start = today
            window_end = today + timedelta(days=7)
        count_row = db.execute(
            """
            SELECT COUNT(*) AS cnt FROM sessions
            WHERE tutor_id = ? AND status = 'confirmed'
              AND session_date >= ? AND session_date < ?
            """,
            session["user_id"],
            window_start.isoformat(),
            window_end.isoformat(),
        )
        session_count = count_row[0]["cnt"]
        paid_sessions = db.execute(
            """
            SELECT session_date, start_time, end_time, hourly_rate_snapshot
            FROM sessions WHERE tutor_id = ? AND payment_status = 'paid'
            """,
            session["user_id"],
        )

        revenue_month = revenue_year = revenue_total = 0.0
        this_year = today.strftime("%Y")
        this_month = today.strftime("%Y-%m")
        for s in paid_sessions:
            amount = compute_hours(s["start_time"], s["end_time"]) * (
                s["hourly_rate_snapshot"] or 0
            )
            revenue_total += amount
            if s["session_date"].startswith(this_year):
                revenue_year += amount
            if s["session_date"].startswith(this_month):
                revenue_month += amount

        return render_template(
            "home_tutor.html",
            needs_action=needs_action,
            upcoming_sessions=upcoming_sessions,
            range=range_,
            session_count=session_count,
            revenue_month=revenue_month,
            revenue_year=revenue_year,
            revenue_total=revenue_total,
        )


@app.route("/find-tutors")
@login_required
@role_required("student")
def find_tutors():
    subject_query = request.args.get("subject", "").strip()
    city_query = request.args.get("city", "").strip()
    zip_query = request.args.get("zip_code", "").strip()

    conditions = ["role = 'tutor'"]
    params = []

    if subject_query:
        conditions.append("id IN (SELECT tutor_id FROM tutor_subjects WHERE subject_name LIKE ?)")
        params.append(f"%{subject_query}%")
    if city_query:
        conditions.append("city LIKE ?")
        params.append(f"%{city_query}%")
    if zip_query:
        conditions.append("zip_code = ?")
        params.append(zip_query)

    where_clause = " AND ".join(conditions)
    tutors = db.execute(f"SELECT * FROM users WHERE {where_clause} ORDER BY last_name", *params)
    subject_rows = db.execute(
        "SELECT tutor_id, GROUP_CONCAT(subject_name, ', ') AS subjects_csv FROM tutor_subjects GROUP BY tutor_id"
    )
    subjects_by_tutor = {row["tutor_id"]: row["subjects_csv"] for row in subject_rows}
    for t in tutors:
        t["subjects_csv"] = subjects_by_tutor.get(t["id"], "")

    return render_template(
        "find_tutors.html",
        tutors=tutors,
        subject_query=subject_query,
        city_query=city_query,
        zip_query=zip_query,
    )


@app.route("/my-tutors")
@login_required
@role_required("student")
def my_tutors():
    accepted = db.execute(
        """
        SELECT connections.id AS connection_id, users.id AS tutor_id,
               users.first_name AS tutor_first_name, users.last_name AS tutor_last_name
        FROM connections JOIN users ON connections.tutor_id = users.id
        WHERE connections.student_id = ? AND connections.status = 'accepted'
        ORDER BY users.last_name
        """,
        session["user_id"],
    )

    pending_incoming = db.execute(
        """
        SELECT connections.id, users.first_name AS tutor_first_name, users.last_name AS tutor_last_name
        FROM connections JOIN users ON connections.tutor_id = users.id
        WHERE connections.student_id = ? AND connections.status = 'pending' AND connections.requested_by != ?
        """,
        session["user_id"],
        session["user_id"],
    )

    pending_outgoing = db.execute(
        """
        SELECT connections.id, users.first_name AS tutor_first_name, users.last_name AS tutor_last_name
        FROM connections JOIN users ON connections.tutor_id = users.id
        WHERE connections.student_id = ? AND connections.status = 'pending' AND connections.requested_by = ?
        """,
        session["user_id"],
        session["user_id"],
    )

    return render_template(
        "my_tutors.html",
        accepted=accepted,
        pending_incoming=pending_incoming,
        pending_outgoing=pending_outgoing,
    )


@app.route("/my-students")
@login_required
@role_required("tutor")
def my_students():
    accepted = db.execute(
        """
        SELECT connections.id AS connection_id, connections.tutor_notes,
               users.id AS student_id, users.first_name AS student_first_name, users.last_name AS student_last_name
        FROM connections JOIN users ON connections.student_id = users.id
        WHERE connections.tutor_id = ? AND connections.status = 'accepted'
        ORDER BY users.last_name
        """,
        session["user_id"],
    )
    # pending_incoming / pending_outgoing below follow the exact same shape as
    # my_tutors(), with tutor_id/student_id swapped.
    pending_incoming = db.execute(
        """
        SELECT connections.id, users.first_name AS student_first_name, users.last_name AS student_last_name
        FROM connections JOIN users ON connections.student_id = users.id
        WHERE connections.tutor_id = ? AND connections.status = 'pending' AND connections.requested_by != ?
        """,
        session["user_id"],
        session["user_id"],
    )

    pending_outgoing = db.execute(
        """
        SELECT connections.id, users.first_name AS student_first_name, users.last_name AS student_last_name
        FROM connections JOIN users ON connections.student_id = users.id
        WHERE connections.tutor_id = ? AND connections.status = 'pending' AND connections.requested_by = ?
        """,
        session["user_id"],
        session["user_id"],
    )

    return render_template(
        "my_students.html",
        accepted=accepted,
        pending_incoming=pending_incoming,
        pending_outgoing=pending_outgoing,
    )


@app.route("/connect", methods=["POST"])
@login_required
def connect():
    target_username = request.form.get("target_username", "").strip()
    if not target_username:
        return apology("must provide a username", 400)

    rows = db.execute("SELECT * FROM users WHERE username = ?", target_username)
    if len(rows) != 1:
        return apology("no user with that username", 404)
    target = rows[0]

    if target["id"] == session["user_id"]:
        return apology("you can't connect to yourself", 400)
    if target["role"] == session["role"]:
        other = "tutor" if session["role"] == "student" else "student"
        return apology(f"you can only connect with a {other}", 400)
    if session["role"] == "student":
        tutor_id, student_id = target["id"], session["user_id"]
    else:
        tutor_id, student_id = session["user_id"], target["id"]

    existing = db.execute(
        "SELECT id FROM connections WHERE tutor_id = ? AND student_id = ?", tutor_id, student_id
    )
    if len(existing) > 0:
        return apology("a connection already exists with that user", 400)

    db.execute(
        "INSERT INTO connections (tutor_id, student_id, requested_by) VALUES (?, ?, ?)",
        tutor_id,
        student_id,
        session["user_id"],
    )

    return redirect("/my-tutors" if session["role"] == "student" else "/my-students")


@app.route("/connections/<int:connection_id>/respond", methods=["POST"])
@login_required
def respond_connection(connection_id):
    rows = db.execute("SELECT * FROM connections WHERE id = ?", connection_id)
    if len(rows) != 1:
        return apology("connection not found", 404)
    conn = rows[0]

    is_party = session["user_id"] in (conn["tutor_id"], conn["student_id"])
    if not is_party or session["user_id"] == conn["requested_by"] or conn["status"] != "pending":
        return apology("not authorized", 403)

    action = request.form.get("action")
    if action not in ("accept", "decline"):
        return apology("invalid action", 400)

    db.execute(
        "UPDATE connections SET status = ? WHERE id = ?",
        "accepted" if action == "accept" else "declined",
        connection_id,
    )

    return redirect("/my-tutors" if session["role"] == "student" else "/my-students")


@app.route("/connections/<int:connection_id>/notes", methods=["POST"])
@login_required
@role_required("tutor")
def update_notes(connection_id):
    rows = db.execute("SELECT * FROM connections WHERE id = ?", connection_id)
    if len(rows) != 1 or rows[0]["tutor_id"] != session["user_id"]:
        return apology("not authorized", 403)

    db.execute(
        "UPDATE connections SET tutor_notes = ? WHERE id = ?",
        request.form.get("tutor_notes", ""),
        connection_id,
    )
    return redirect("/my-students")


@app.route("/calendar")
@login_required
def calendar_view():
    today = date.today()
    year = request.args.get("year", type=int, default=today.year)
    month = request.args.get("month", type=int, default=today.month)

    cal = pycalendar.Calendar(firstweekday=0)
    weeks = cal.monthdayscalendar(year, month)
    prefix = f"{year:04d}-{month:02d}"
    role_col = "student_id" if session["role"] == "student" else "tutor_id"

    rows = db.execute(
        f"""
        SELECT sessions.* FROM sessions
        WHERE sessions.{role_col} = ? AND sessions.session_date LIKE ?
          AND sessions.status IN ('requested', 'confirmed', 'completed')
        ORDER BY sessions.start_time
        """,
        session["user_id"],
        f"{prefix}%",
    )
    sessions_by_day = {}
    for r in rows:
        day = int(r["session_date"].split("-")[2])
        sessions_by_day.setdefault(day, []).append(
            {"id": r["id"], "subject_name": r["subject_name"]}
        )

    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1
    if month == 12:
        next_year, next_month = year + 1, 1
    else:
        next_year, next_month = year, month + 1

    return render_template(
        "calendar.html",
        weeks=weeks,
        sessions_by_day=sessions_by_day,
        year=year,
        month=month,
        month_name=pycalendar.month_name[month],
        prev_year=prev_year,
        prev_month=prev_month,
        next_year=next_year,
        next_month=next_month,
    )


@app.route("/session/new", methods=["GET", "POST"])
@login_required
def new_session():
    if session["role"] == "student":
        connections = db.execute(
            """
            SELECT users.id AS other_id, users.first_name AS other_first_name, users.last_name AS other_last_name
            FROM connections JOIN users ON connections.tutor_id = users.id
            WHERE connections.student_id = ? AND connections.status = 'accepted'
            """,
            session["user_id"],
        )
    else:
        connections = db.execute(
            """
            SELECT users.id AS other_id, users.first_name AS other_first_name, users.last_name AS other_last_name
            FROM connections JOIN users ON connections.student_id = users.id
            WHERE connections.tutor_id = ? AND connections.status = 'accepted'
            """,
            session["user_id"],
        )
    if request.method == "POST":
        counterpart_id = request.form.get("counterpart_id", type=int)
        subject_name = request.form.get("subject_name", "").strip()
        session_date = request.form.get("session_date")
        start_time = request.form.get("start_time")
        end_time = request.form.get("end_time")
        topics_to_cover = request.form.get("topics_to_cover", "")

        if not (counterpart_id and subject_name and session_date and start_time and end_time):
            return apology("all fields except topics are required", 400)
        if session_date < date.today().isoformat():
            return apology("session date can't be in the past", 400)
        if start_time >= end_time:
            return apology("start time must be before end time", 400)
        if session["role"] == "student":
            tutor_id, student_id = counterpart_id, session["user_id"]
        else:
            tutor_id, student_id = session["user_id"], counterpart_id

        conn_check = db.execute(
            "SELECT id FROM connections WHERE tutor_id = ? AND student_id = ? AND status = 'accepted'",
            tutor_id,
            student_id,
        )
        if len(conn_check) != 1:
            return apology("you must be connected with this person first", 403)
        overlap = db.execute(
            """
            SELECT id FROM sessions
            WHERE tutor_id = ? AND session_date = ? AND status = 'confirmed'
              AND NOT (end_time <= ? OR start_time >= ?)
            """,
            tutor_id,
            session_date,
            start_time,
            end_time,
        )
        if len(overlap) > 0:
            return apology("tutor already has a confirmed session at that time", 400)
        tutor_row = db.execute("SELECT hourly_rate FROM users WHERE id = ?", tutor_id)
        rate = tutor_row[0]["hourly_rate"] if tutor_row else None

        new_id = db.execute(
            """
            INSERT INTO sessions
                (tutor_id, student_id, subject_name, session_date, start_time, end_time,
                 requested_by, topics_to_cover, hourly_rate_snapshot)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            tutor_id,
            student_id,
            subject_name,
            session_date,
            start_time,
            end_time,
            session["user_id"],
            topics_to_cover,
            rate,
        )

        return redirect(f"/session/{new_id}")

    return render_template("request_session.html", connections=connections)


@app.route("/session/<int:session_id>")
@login_required
def session_detail(session_id):
    rows = db.execute(
        """
        SELECT sessions.*, tutor.first_name || ' ' || tutor.last_name AS tutor_name,
               student.first_name || ' ' || student.last_name AS student_name
        FROM sessions
        JOIN users tutor ON sessions.tutor_id = tutor.id
        JOIN users student ON sessions.student_id = student.id
        WHERE sessions.id = ?
        """,
        session_id,
    )
    if len(rows) != 1:
        return apology("session not found", 404)
    s = rows[0]

    if session["user_id"] not in (s["tutor_id"], s["student_id"]):
        return apology("not authorized", 403)

    return render_template("session_detail.html", s=s)


@app.route("/session/<int:session_id>/respond", methods=["POST"])
@login_required
def respond_session(session_id):
    rows = db.execute("SELECT * FROM sessions WHERE id = ?", session_id)
    if len(rows) != 1:
        return apology("session not found", 404)
    s = rows[0]

    is_party = session["user_id"] in (s["tutor_id"], s["student_id"])
    if not is_party or session["user_id"] == s["requested_by"] or s["status"] != "requested":
        return apology("not authorized", 403)

    action = request.form.get("action")
    if action not in ("confirm", "decline"):
        return apology("invalid action", 400)

    db.execute(
        "UPDATE sessions SET status = ? WHERE id = ?",
        "confirmed" if action == "confirm" else "declined",
        session_id,
    )
    return redirect(f"/session/{session_id}")


@app.route("/session/<int:session_id>/update", methods=["POST"])
@login_required
def update_session(session_id):
    rows = db.execute("SELECT * FROM sessions WHERE id = ?", session_id)
    if len(rows) != 1:
        return apology("session not found", 404)
    s = rows[0]

    if session["user_id"] not in (s["tutor_id"], s["student_id"]):
        return apology("not authorized", 403)

    field = request.form.get("field")

    if field == "topics_to_cover":
        db.execute(
            "UPDATE sessions SET topics_to_cover = ? WHERE id = ?",
            request.form.get("value", ""),
            session_id,
        )

    elif field == "topics_covered":
        db.execute(
            "UPDATE sessions SET topics_covered = ? WHERE id = ?",
            request.form.get("value", ""),
            session_id,
        )
    elif field == "mark_completed":
        if session["user_id"] != s["tutor_id"]:
            return apology("only the tutor can mark a session completed", 403)
        if s["status"] != "confirmed":
            return apology("only confirmed sessions can be completed", 400)
        session_end = datetime.strptime(f"{s['session_date']} {s['end_time']}", "%Y-%m-%d %H:%M")
        if session_end > datetime.now():
            return apology("this session hasn't happened yet", 400)
        db.execute("UPDATE sessions SET status = 'completed' WHERE id = ?", session_id)
    elif field == "toggle_payment":
        if session["user_id"] != s["tutor_id"]:
            return apology("only the tutor can update payment status", 403)
        db.execute(
            "UPDATE sessions SET payment_status = ? WHERE id = ?",
            "unpaid" if s["payment_status"] == "paid" else "paid",
            session_id,
        )

    elif field == "cancel":
        if s["status"] not in ("requested", "confirmed"):
            return apology("this session can't be cancelled", 400)
        db.execute("UPDATE sessions SET status = 'cancelled' WHERE id = ?", session_id)

    else:
        return apology("unknown field", 400)

    return redirect(f"/session/{session_id}")


@app.route("/messages")
@login_required
def messages_list():
    if session["role"] == "student":
        connections = db.execute(
            """
            SELECT users.id AS other_id, users.first_name AS other_first_name, users.last_name AS other_last_name
            FROM connections JOIN users ON connections.tutor_id = users.id
            WHERE connections.student_id = ? AND connections.status = 'accepted'
            """,
            session["user_id"],
        )
    else:
        connections = db.execute(
            """
            SELECT users.id AS other_id, users.first_name AS other_first_name, users.last_name AS other_last_name
            FROM connections JOIN users ON connections.student_id = users.id
            WHERE connections.tutor_id = ? AND connections.status = 'accepted'
            """,
            session["user_id"],
        )

    threads = []
    for c in connections:
        last = db.execute(
            """
            SELECT body FROM messages
            WHERE (sender_id = ? AND recipient_id = ?) OR (sender_id = ? AND recipient_id = ?)
            ORDER BY created_at DESC LIMIT 1
            """,
            session["user_id"],
            c["other_id"],
            c["other_id"],
            session["user_id"],
        )
        threads.append(
            {
                "other_id": c["other_id"],
                "other_first_name": c["other_first_name"],
                "other_last_name": c["other_last_name"],
                "last_message": last[0]["body"] if last else None,
            }
        )

    return render_template("messages_list.html", threads=threads)


@app.route("/messages/<int:other_id>")
@login_required
def conversation(other_id):
    connected = db.execute(
        """
        SELECT id FROM connections WHERE status = 'accepted'
          AND ((tutor_id = ? AND student_id = ?) OR (tutor_id = ? AND student_id = ?))
        """,
        session["user_id"],
        other_id,
        other_id,
        session["user_id"],
    )
    if len(connected) != 1:
        return apology("you're not connected with this user", 403)
    other_rows = db.execute("SELECT first_name, last_name FROM users WHERE id = ?", other_id)
    if len(other_rows) != 1:
        return apology("user not found", 404)

    messages = db.execute(
        """
        SELECT * FROM messages
        WHERE (sender_id = ? AND recipient_id = ?) OR (sender_id = ? AND recipient_id = ?)
        ORDER BY created_at ASC
        """,
        session["user_id"],
        other_id,
        other_id,
        session["user_id"],
    )

    db.execute(
        "UPDATE messages SET read_at = CURRENT_TIMESTAMP WHERE recipient_id = ? AND sender_id = ? AND read_at IS NULL",
        session["user_id"],
        other_id,
    )

    last_timestamp = messages[-1]["created_at"] if messages else "1970-01-01 00:00:00"

    return render_template(
        "conversation.html",
        messages=messages,
        other_id=other_id,
        other_first_name=other_rows[0]["first_name"],
        other_last_name=other_rows[0]["last_name"],
        last_timestamp=last_timestamp,
    )


@app.route("/messages/<int:other_id>/send", methods=["POST"])
@login_required
def send_message(other_id):
    connected = db.execute(
        """
        SELECT id FROM connections WHERE status = 'accepted'
          AND ((tutor_id = ? AND student_id = ?) OR (tutor_id = ? AND student_id = ?))
        """,
        session["user_id"],
        other_id,
        other_id,
        session["user_id"],
    )
    if len(connected) != 1:
        return apology("you're not connected with this user", 403)

    body = request.form.get("body", "").strip()
    if body:
        db.execute(
            "INSERT INTO messages (sender_id, recipient_id, body) VALUES (?, ?, ?)",
            session["user_id"],
            other_id,
            body,
        )
    return redirect(f"/messages/{other_id}")


@app.route("/messages/<int:other_id>/poll")
@login_required
def poll_messages(other_id):
    connected = db.execute(
        """
        SELECT id FROM connections WHERE status = 'accepted'
          AND ((tutor_id = ? AND student_id = ?) OR (tutor_id = ? AND student_id = ?))
        """,
        session["user_id"],
        other_id,
        other_id,
        session["user_id"],
    )
    if len(connected) != 1:
        return apology("you're not connected with this user", 403)

    since = request.args.get("since", "1970-01-01 00:00:00")
    rows = db.execute(
        """
        SELECT * FROM messages
        WHERE ((sender_id = ? AND recipient_id = ?) OR (sender_id = ? AND recipient_id = ?))
          AND created_at > ?
        ORDER BY created_at ASC
        """,
        session["user_id"],
        other_id,
        other_id,
        session["user_id"],
        since,
    )

    return jsonify(
        [
            {
                "id": r["id"],
                "body": r["body"],
                "created_at": str(r["created_at"]),
                "mine": r["sender_id"] == session["user_id"],
            }
            for r in rows
        ]
    )


@app.route("/account", methods=["GET", "POST"])
@login_required
def account():
    if request.method == "POST":
        first_name = request.form.get("first_name")
        last_name = request.form.get("last_name")
        street_address = request.form.get("street_address")
        city = request.form.get("city")
        state = request.form.get("state")
        zip_code = request.form.get("zip_code")

        if not (first_name and last_name and street_address and city and state and zip_code):
            return apology("all fields are required", 400)

        db.execute(
            """
            UPDATE users SET first_name = ?, last_name = ?, street_address = ?, city = ?, state = ?, zip_code = ?
            WHERE id = ?
            """,
            first_name,
            last_name,
            street_address,
            city,
            state,
            zip_code,
            session["user_id"],
        )

        if session["role"] == "tutor":
            hourly_rate = request.form.get("hourly_rate", type=float)
            bio = request.form.get("bio", "")
            db.execute(
                "UPDATE users SET hourly_rate = ?, bio = ? WHERE id = ?",
                hourly_rate,
                bio,
                session["user_id"],
            )
        new_password = request.form.get("new_password")
        confirm_new_password = request.form.get("confirm_new_password")
        if new_password or confirm_new_password:
            if new_password != confirm_new_password:
                return apology("new passwords must match", 400)
            db.execute(
                "UPDATE users SET hash = ? WHERE id = ?",
                generate_password_hash(new_password),
                session["user_id"],
            )

        file = request.files.get("profile_pic")
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(f"user{session['user_id']}_{file.filename}")
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            file.save(os.path.join(UPLOAD_FOLDER, filename))
            db.execute(
                "UPDATE users SET profile_pic = ? WHERE id = ?", filename, session["user_id"]
            )

        flash("Account updated.")
        return redirect("/account")
    rows = db.execute("SELECT * FROM users WHERE id = ?", session["user_id"])
    subjects = []
    if session["role"] == "tutor":
        subjects = db.execute(
            "SELECT * FROM tutor_subjects WHERE tutor_id = ? ORDER BY subject_name",
            session["user_id"],
        )
    return render_template("account_settings.html", user=rows[0], subjects=subjects)


@app.route("/account/subjects", methods=["POST"])
@login_required
@role_required("tutor")
def add_subject():
    subject_name = request.form.get("subject_name", "").strip()
    if not subject_name:
        return apology("subject name required", 400)

    existing = db.execute(
        "SELECT id FROM tutor_subjects WHERE tutor_id = ? AND subject_name = ?",
        session["user_id"],
        subject_name,
    )
    if len(existing) == 0:
        db.execute(
            "INSERT INTO tutor_subjects (tutor_id, subject_name) VALUES (?, ?)",
            session["user_id"],
            subject_name,
        )
    return redirect("/account")


@app.route("/account/subjects/<int:subject_id>/delete", methods=["POST"])
@login_required
@role_required("tutor")
def delete_subject(subject_id):
    rows = db.execute("SELECT * FROM tutor_subjects WHERE id = ?", subject_id)
    if len(rows) != 1 or rows[0]["tutor_id"] != session["user_id"]:
        return apology("not authorized", 403)
    db.execute("DELETE FROM tutor_subjects WHERE id = ?", subject_id)
    return redirect("/account")


if __name__ == "__main__":
    app.run(debug=True)
