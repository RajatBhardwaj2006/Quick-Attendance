import json
import secrets
import sqlite3
import string
from datetime import datetime, time as dt_time, timedelta, timezone

import bcrypt

from src.database.config import get_connection


def _hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _role_table(role: str) -> tuple[str, str]:
    if role == "teacher":
        return "teacher", "teacher_id"
    if role == "student":
        return "students", "student_id"
    raise ValueError(f"Unsupported role: {role!r}")


def _row_dict(row: sqlite3.Row | None, *, drop_password: bool = False) -> dict | None:
    if row is None:
        return None
    data = dict(row)
    if drop_password:
        data.pop("password_hash", None)
    return data


def _parse_embedding(value):
    if value is None:
        return None
    if isinstance(value, str):
        return json.loads(value)
    return value


def parse_hhmm(value: str, fallback: str = "09:00") -> dt_time:
    """Parse 'HH:MM' into a datetime.time object."""
    raw = (value or fallback).strip()
    parts = raw.split(":")
    if len(parts) < 2:
        raise ValueError(f"Invalid time format: {value!r}. Expected HH:MM.")
    hour, minute = int(parts[0]), int(parts[1])
    return dt_time(hour=hour, minute=minute)


def format_hhmm_12h(value: str) -> str:
    """Format 'HH:MM' as e.g. '09:00 AM'."""
    t = parse_hhmm(value)
    return datetime.combine(datetime.now().date(), t).strftime("%I:%M %p")


def format_time_date(iso_value: str | None) -> str:
    """Convert an ISO-8601 timestamp into local 'HH:MM AM/PM · DD Mon YYYY'."""
    if not iso_value:
        return "—"
    try:
        raw = str(iso_value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local_dt = dt.astimezone()
        return local_dt.strftime("%I:%M %p · %d %b %Y")
    except ValueError:
        return str(iso_value)


def validate_schedule(start_time: str, end_time: str, grace_minutes: int) -> tuple[str, str, int]:
    """Validate and normalize class schedule fields."""
    st_t = parse_hhmm(start_time)
    en_t = parse_hhmm(end_time)
    grace = int(grace_minutes)
    if (en_t.hour, en_t.minute) <= (st_t.hour, st_t.minute):
        raise ValueError("Class end time must be after class start time.")
    if grace < 1:
        raise ValueError("Attendance grace window must be at least 1 minute.")
    return st_t.strftime("%H:%M"), en_t.strftime("%H:%M"), grace


def evaluate_attendance_window(subject: dict, now: datetime | None = None) -> dict:
    """Check whether `now` falls inside the subject's present-marking window."""
    current = now.astimezone() if (now and now.tzinfo) else (now or datetime.now().astimezone())
    start_str = subject.get("class_start_time") or "09:00"
    end_str = subject.get("class_end_time") or "10:00"
    grace = int(subject.get("grace_minutes") or 10)

    start_t = parse_hhmm(start_str, "09:00")
    end_t = parse_hhmm(end_str, "10:00")

    today = current.date()
    start_dt = datetime.combine(today, start_t, tzinfo=current.tzinfo)
    end_dt = datetime.combine(today, end_t, tzinfo=current.tzinfo)
    cutoff_dt = min(start_dt + timedelta(minutes=grace), end_dt)

    is_open = start_dt <= current <= cutoff_dt
    if is_open:
        status = "open"
    elif current < start_dt:
        status = "before"
    else:
        status = "closed"

    return {
        "is_open": is_open,
        "status": status,
        "now_label": current.strftime("%I:%M %p · %d %b %Y"),
        "class_label": f"{start_dt.strftime('%I:%M %p')} – {end_dt.strftime('%I:%M %p')}",
        "window_label": f"{start_dt.strftime('%I:%M %p')} – {cutoff_dt.strftime('%I:%M %p')}",
        "start_dt": start_dt,
        "cutoff_dt": cutoff_dt,
        "end_dt": end_dt,
    }


def register_user(role, name, email, username, password):
    table, id_col = _role_table(role)
    clean_name = name.strip()
    clean_email = email.strip().lower()
    clean_username = username.strip().lower()
    password_hash = _hash(password)
    try:
        with get_connection() as conn:
            cur = conn.execute(
                f"INSERT INTO {table} (name, email, user_name, password_hash) VALUES (?, ?, ?, ?)",
                (clean_name, clean_email, clean_username, password_hash),
            )
            row = conn.execute(
                f"SELECT * FROM {table} WHERE {id_col} = ?",
                (cur.lastrowid,),
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ValueError("An account with that username or email already exists.") from exc
    return _row_dict(row, drop_password=True)


def login_user(role, username, password):
    table, _ = _role_table(role)
    clean_username = username.strip().lower()
    with get_connection() as conn:
        row = conn.execute(
            f"SELECT * FROM {table} WHERE user_name = ? LIMIT 1",
            (clean_username,),
        ).fetchone()
    if not row:
        return None
    user = dict(row)
    if not _verify(password, user.get("password_hash", "")):
        return None
    user.pop("password_hash", None)
    return user


def get_profile_by_id(user_id, role):
    table, id_col = _role_table(role)
    with get_connection() as conn:
        row = conn.execute(
            f"SELECT * FROM {table} WHERE {id_col} = ? LIMIT 1",
            (user_id,),
        ).fetchone()
    return _row_dict(row, drop_password=True)


def create_subject(
    teacher_id,
    code,
    name,
    section,
    class_start_time="09:00",
    class_end_time="10:00",
    grace_minutes=10,
):
    alphabet = string.ascii_uppercase + string.digits
    clean_code = code.strip().upper()
    clean_name = name.strip()
    clean_section = section.strip() or "N/A"
    start_norm, end_norm, grace_norm = validate_schedule(
        class_start_time, class_end_time, grace_minutes
    )
    with get_connection() as conn:
        for _ in range(10):
            join_code = "".join(secrets.choice(alphabet) for _ in range(7))
            try:
                cur = conn.execute(
                    """
                    INSERT INTO subjects (
                        teacher_id, subject_code, name, section, join_code,
                        class_start_time, class_end_time, grace_minutes
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        teacher_id,
                        clean_code,
                        clean_name,
                        clean_section,
                        join_code,
                        start_norm,
                        end_norm,
                        grace_norm,
                    ),
                )
                row = conn.execute(
                    "SELECT * FROM subjects WHERE subject_id = ?",
                    (cur.lastrowid,),
                ).fetchone()
                return _row_dict(row)
            except sqlite3.IntegrityError:
                continue
    raise RuntimeError("Could not generate a unique joining code. Please try again.")


def update_subject_schedule(
    subject_id, teacher_id, class_start_time, class_end_time, grace_minutes
) -> bool:
    """Update a subject's class schedule and attendance window (owner-only)."""
    start_norm, end_norm, grace_norm = validate_schedule(
        class_start_time, class_end_time, grace_minutes
    )
    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE subjects
            SET class_start_time = ?, class_end_time = ?, grace_minutes = ?
            WHERE subject_id = ? AND teacher_id = ?
            """,
            (start_norm, end_norm, grace_norm, subject_id, teacher_id),
        )
    return cur.rowcount > 0


def teacher_subjects(teacher_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM subjects WHERE teacher_id = ? ORDER BY subject_id DESC",
            (teacher_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_subject(subject_id, teacher_id) -> bool:
    """Delete a subject owned by teacher_id (cascades enrollments, sessions, and attendance)."""
    with get_connection() as conn:
        cur = conn.execute(
            "DELETE FROM subjects WHERE subject_id = ? AND teacher_id = ?",
            (subject_id, teacher_id),
        )
    return cur.rowcount > 0


def teacher_overview_stats(teacher_id) -> dict:
    """Return aggregate counts across all subjects owned by teacher_id."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM subjects WHERE teacher_id = ?) AS total_subjects,
                (SELECT COUNT(*)
                 FROM subject_student ss
                 JOIN subjects s ON s.subject_id = ss.subject_id
                 WHERE s.teacher_id = ?) AS total_enrollments,
                (SELECT COUNT(DISTINCT ss.student_id)
                 FROM subject_student ss
                 JOIN subjects s ON s.subject_id = ss.subject_id
                 WHERE s.teacher_id = ?) AS unique_students,
                (SELECT COUNT(*)
                 FROM attendance_sessions a_s
                 JOIN subjects s ON s.subject_id = a_s.subject_id
                 WHERE s.teacher_id = ?) AS total_sessions
            """,
            (teacher_id, teacher_id, teacher_id, teacher_id),
        ).fetchone()
    return (
        dict(row)
        if row
        else {
            "total_subjects": 0,
            "total_enrollments": 0,
            "unique_students": 0,
            "total_sessions": 0,
        }
    )


def subject_attendance_summary(subject_id) -> dict:
    """Return subject-level totals and per-student attendance breakdown."""
    with get_connection() as conn:
        session_row = conn.execute(
            "SELECT COUNT(*) AS total_sessions FROM attendance_sessions WHERE subject_id = ?",
            (subject_id,),
        ).fetchone()
        total_sessions = int(session_row["total_sessions"]) if session_row else 0

        student_rows = conn.execute(
            """
            SELECT
                st.student_id,
                st.name,
                st.user_name,
                st.email,
                COALESCE(SUM(CASE WHEN a.if_present = 1 THEN 1 ELSE 0 END), 0) AS present,
                COALESCE(SUM(CASE WHEN a.if_present = 0 THEN 1 ELSE 0 END), 0) AS absent,
                COUNT(a.id) AS marked_sessions
            FROM subject_student ss
            JOIN students st ON st.student_id = ss.student_id
            LEFT JOIN attendance a
                ON a.subject_id = ss.subject_id AND a.student_id = ss.student_id
            WHERE ss.subject_id = ?
            GROUP BY st.student_id, st.name, st.user_name, st.email
            ORDER BY st.name COLLATE NOCASE ASC
            """,
            (subject_id,),
        ).fetchall()

    students = []
    present_marks = 0
    total_marks = 0
    for r in student_rows:
        present = int(r["present"])
        absent = int(r["absent"])
        marked = int(r["marked_sessions"])
        present_marks += present
        total_marks += marked
        pct = round((present / marked) * 100, 1) if marked > 0 else None
        students.append(
            {
                "student_id": r["student_id"],
                "name": r["name"],
                "user_name": r["user_name"],
                "email": r["email"],
                "present": present,
                "absent": absent,
                "marked_sessions": marked,
                "attendance_pct": pct,
            }
        )

    rate = round((present_marks / total_marks) * 100, 1) if total_marks > 0 else None
    return {
        "total_students": len(students),
        "total_sessions": total_sessions,
        "total_marks": total_marks,
        "present_marks": present_marks,
        "attendance_rate": rate,
        "students": students,
    }


def student_subjects(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT s.*
            FROM subject_student ss
            JOIN subjects s ON s.subject_id = ss.subject_id
            WHERE ss.student_id = ?
            ORDER BY s.subject_id DESC
            """,
            (student_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def enroll_student(student_id, join_code):
    clean_code = join_code.strip().upper()
    with get_connection() as conn:
        found = conn.execute(
            "SELECT subject_id FROM subjects WHERE join_code = ? LIMIT 1",
            (clean_code,),
        ).fetchone()
        if not found:
            raise ValueError("No subject found for that joining code.")
        conn.execute(
            """
            INSERT INTO subject_student (subject_id, student_id)
            VALUES (?, ?)
            ON CONFLICT(subject_id, student_id) DO NOTHING
            """,
            (found["subject_id"], student_id),
        )


def subject_students(subject_id):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT st.student_id, st.name, st.user_name, st.email
            FROM subject_student ss
            JOIN students st ON st.student_id = ss.student_id
            WHERE ss.subject_id = ?
            ORDER BY st.name COLLATE NOCASE ASC
            """,
            (subject_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def create_attendance_session(subject_id, teacher_id, method):
    started_at = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO attendance_sessions (subject_id, teacher_id, method, started_at)
            VALUES (?, ?, ?, ?)
            """,
            (subject_id, teacher_id, method, started_at),
        )
        row = conn.execute(
            "SELECT * FROM attendance_sessions WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()
    return _row_dict(row)


def _get_or_create_today_session(conn, subject_id, teacher_id, method, now: datetime) -> int:
    """Reuse today's session for the same subject (in local calendar date) or create one."""
    local_date = now.astimezone().date()
    rows = conn.execute(
        """
        SELECT id, started_at FROM attendance_sessions
        WHERE subject_id = ?
        ORDER BY id DESC
        LIMIT 20
        """,
        (subject_id,),
    ).fetchall()
    for r in rows:
        try:
            dt = datetime.fromisoformat(str(r["started_at"]).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt.astimezone().date() == local_date:
                return int(r["id"])
        except ValueError:
            continue
    if teacher_id is None:
        raise ValueError("This subject has no assigned teacher for creating an attendance session.")
    started_at = now.astimezone(timezone.utc).isoformat()
    cur = conn.execute(
        """
        INSERT INTO attendance_sessions (subject_id, teacher_id, method, started_at)
        VALUES (?, ?, ?, ?)
        """,
        (subject_id, teacher_id, method, started_at),
    )
    return int(cur.lastrowid)


def mark_attendance(session_id, subject_id, student_id, status, method):
    timestamp = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO attendance (session_id, subject_id, student_id, if_present, method, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, student_id) DO UPDATE SET
                if_present = excluded.if_present,
                method = excluded.method,
                timestamp = excluded.timestamp
            """,
            (session_id, subject_id, student_id, int(bool(status)), method, timestamp),
        )


def mark_student_attendance_by_code(
    student_id,
    subject_code: str,
    *,
    subject_id: int | None = None,
    now: datetime | None = None,
) -> dict:
    """Record student self-attendance using subject_code and enforce the subject's time bracket."""
    clean_code = (subject_code or "").strip().upper()
    if not clean_code:
        raise ValueError("Please enter a subject code.")

    current = now.astimezone() if (now and now.tzinfo) else (now or datetime.now().astimezone())

    with get_connection() as conn:
        if subject_id is not None:
            matches = conn.execute(
                """
                SELECT s.*
                FROM subject_student ss
                JOIN subjects s ON s.subject_id = ss.subject_id
                WHERE ss.student_id = ? AND s.subject_id = ? AND UPPER(s.subject_code) = ?
                """,
                (student_id, subject_id, clean_code),
            ).fetchall()
        else:
            matches = conn.execute(
                """
                SELECT s.*
                FROM subject_student ss
                JOIN subjects s ON s.subject_id = ss.subject_id
                WHERE ss.student_id = ? AND UPPER(s.subject_code) = ?
                ORDER BY s.subject_id DESC
                """,
                (student_id, clean_code),
            ).fetchall()

        if not matches:
            raise ValueError(
                f"You are not enrolled in a subject with code '{clean_code}'. "
                "Join the class first using its join code."
            )
        if len(matches) > 1:
            raise ValueError(
                f"Multiple enrolled sections share code '{clean_code}'. Please select the section first."
            )

        subject = dict(matches[0])
        window = evaluate_attendance_window(subject, now=current)
        session_id = _get_or_create_today_session(
            conn, subject["subject_id"], subject["teacher_id"], "manual", current
        )

        existing = conn.execute(
            "SELECT if_present FROM attendance WHERE session_id = ? AND student_id = ? LIMIT 1",
            (session_id, student_id),
        ).fetchone()
        if existing and int(existing["if_present"]) == 1:
            return {
                "subject": subject,
                "present": True,
                "already_present": True,
                "window": window,
            }

        is_present = bool(window["is_open"])
        ts_utc = current.astimezone(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO attendance (session_id, subject_id, student_id, if_present, method, timestamp)
            VALUES (?, ?, ?, ?, 'manual', ?)
            ON CONFLICT(session_id, student_id) DO UPDATE SET
                if_present = excluded.if_present,
                method = excluded.method,
                timestamp = excluded.timestamp
            """,
            (session_id, subject["subject_id"], student_id, int(is_present), ts_utc),
        )

    return {
        "subject": subject,
        "present": is_present,
        "already_present": False,
        "window": window,
    }


def mark_unrecorded_absent_today(
    subject_id, teacher_id, *, now: datetime | None = None
) -> int:
    """Mark all enrolled students without an attendance record today as Absent."""
    current = now.astimezone() if (now and now.tzinfo) else (now or datetime.now().astimezone())
    with get_connection() as conn:
        subj = conn.execute(
            "SELECT * FROM subjects WHERE subject_id = ? AND teacher_id = ? LIMIT 1",
            (subject_id, teacher_id),
        ).fetchone()
        if not subj:
            raise ValueError("Subject not found.")
        window = evaluate_attendance_window(dict(subj), now=current)
        if window["status"] != "closed":
            raise ValueError(
                f"Cannot auto-mark absent yet — window ({window['window_label']}) has not closed."
            )
        session_id = _get_or_create_today_session(conn, subject_id, teacher_id, "manual", current)
        enrolled = conn.execute(
            "SELECT student_id FROM subject_student WHERE subject_id = ?",
            (subject_id,),
        ).fetchall()
        recorded = {
            int(r["student_id"])
            for r in conn.execute(
                "SELECT student_id FROM attendance WHERE session_id = ?",
                (session_id,),
            ).fetchall()
        }
        ts_utc = current.astimezone(timezone.utc).isoformat()
        count = 0
        for row in enrolled:
            sid = int(row["student_id"])
            if sid in recorded:
                continue
            conn.execute(
                """
                INSERT INTO attendance (session_id, subject_id, student_id, if_present, method, timestamp)
                VALUES (?, ?, ?, 0, 'manual', ?)
                """,
                (session_id, subject_id, sid, ts_utc),
            )
            count += 1
    return count


def attendance_for_student(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT a.id, a.timestamp, s.name AS subject_name, s.subject_code,
                   a.if_present, a.method
            FROM attendance a
            JOIN subjects s ON s.subject_id = a.subject_id
            WHERE a.student_id = ?
            ORDER BY a.timestamp DESC, a.id DESC
            """,
            (student_id,),
        ).fetchall()
    return [
        {
            **dict(r),
            "if_present": bool(r["if_present"]),
            "time_date": format_time_date(r["timestamp"]),
        }
        for r in rows
    ]


def attendance_for_subject(subject_id):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT a.id, a.timestamp, st.name AS student_name, st.user_name,
                   a.if_present, a.method
            FROM attendance a
            JOIN students st ON st.student_id = a.student_id
            WHERE a.subject_id = ?
            ORDER BY a.timestamp DESC, a.id DESC
            """,
            (subject_id,),
        ).fetchall()
    return [
        {
            **dict(r),
            "if_present": bool(r["if_present"]),
            "time_date": format_time_date(r["timestamp"]),
        }
        for r in rows
    ]


def save_embedding(role, user_id, kind, embedding):
    table, id_col = _role_table(role)
    if kind not in ("face", "voice"):
        raise ValueError(f"Unsupported embedding kind: {kind!r}")
    if table != "students":
        raise ValueError("Biometric embeddings are currently supported for student accounts only.")
    col = "face_embedding" if kind == "face" else "voice_embedding"
    payload = json.dumps(embedding) if embedding is not None else None
    with get_connection() as conn:
        conn.execute(
            f"UPDATE {table} SET {col} = ? WHERE {id_col} = ?",
            (payload, user_id),
        )


def subject_student_biometrics(subject_id):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT st.student_id, st.name, st.user_name, st.face_embedding, st.voice_embedding
            FROM subject_student ss
            JOIN students st ON st.student_id = ss.student_id
            WHERE ss.subject_id = ?
            """,
            (subject_id,),
        ).fetchall()
    return [
        {
            "student_id": r["student_id"],
            "name": r["name"],
            "user_name": r["user_name"],
            "face_embedding": _parse_embedding(r["face_embedding"]),
            "voice_embedding": _parse_embedding(r["voice_embedding"]),
        }
        for r in rows
    ]


def get_student_biometrics(student_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT face_embedding, voice_embedding FROM students WHERE student_id = ? LIMIT 1",
            (student_id,),
        ).fetchone()
    if not row:
        return {}
    return {
        "face_embedding": _parse_embedding(row["face_embedding"]),
        "voice_embedding": _parse_embedding(row["voice_embedding"]),
    }
