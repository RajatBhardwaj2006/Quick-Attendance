import html
from datetime import datetime, time as dt_time

import pandas as pd
import streamlit as st

from src.components.header import header_dashboard
from src.database.db import (
    attendance_for_subject,
    create_attendance_session,
    create_subject,
    delete_subject,
    evaluate_attendance_window,
    mark_attendance,
    mark_unrecorded_absent_today,
    parse_hhmm,
    subject_attendance_summary,
    subject_student_biometrics,
    subject_students,
    teacher_overview_stats,
    teacher_subjects,
    update_subject_schedule,
)
from src.pipelines.face_pipeline import compare_embeddings as compare_faces
from src.pipelines.face_pipeline import extract_face_embedding
from src.pipelines.voice_pipeline import compare_embeddings as compare_voices
from src.pipelines.voice_pipeline import extract_voice_embedding


def _go_home():
    st.session_state.user = None
    st.session_state.role = None
    st.session_state.page = "home"
    st.session_state.pop("active_session", None)
    st.session_state.pop("teacher_flash", None)
    st.rerun()


def _set_flash(kind: str, message: str):
    st.session_state["teacher_flash"] = (kind, message)


def _show_flash():
    flash = st.session_state.pop("teacher_flash", None)
    if not flash:
        return
    kind, message = flash
    if kind == "success":
        st.success(message)
        st.toast(message, icon="✅")
    elif kind == "error":
        st.error(message)
        st.toast(message, icon="⚠️")
    else:
        st.info(message)
        st.toast(message)


def _student_attendance_df(student_rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "Name": r["name"],
            "Username": r["user_name"],
            "Email": r["email"],
            "Present": r["present"],
            "Absent": r["absent"],
            "Marked": r["marked_sessions"],
            "Attendance %": f"{r['attendance_pct']}%" if r["attendance_pct"] is not None else "N/A",
        }
        for r in student_rows
    ])


def _attendance_log_df(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "ID": r["id"],
            "Time / Date": r["time_date"],
            "Student": r["student_name"],
            "Username": r["user_name"],
            "Status": "Present" if r["if_present"] else "Absent",
            "Method": r["method"],
        }
        for r in rows
    ])


def _window_pill_html(window: dict) -> str:
    if window["status"] == "open":
        return "<span class='code-badge window-open'>Window: <strong>OPEN</strong></span>"
    if window["status"] == "before":
        return "<span class='code-badge window-before'>Window: <strong>NOT STARTED</strong></span>"
    return "<span class='code-badge window-closed'>Window: <strong>CLOSED</strong></span>"


def _render_schedule_banner(window: dict):
    if window["status"] == "open":
        st.success(
            f"Attendance window is **OPEN** ({window['window_label']}) · "
            f"Class: {window['class_label']} · Now: {window['now_label']}"
        )
    elif window["status"] == "before":
        st.warning(
            f"Attendance window has not started yet ({window['window_label']}) · "
            f"Class: {window['class_label']} · Now: {window['now_label']}. "
            "Outside this window, attendance is marked **Absent** automatically."
        )
    else:
        st.warning(
            f"Attendance window is **CLOSED** ({window['window_label']}) · "
            f"Class: {window['class_label']} · Now: {window['now_label']}. "
            "Outside this window, attendance is marked **Absent** automatically."
        )


def teacher_screen():
    u = st.session_state.user
    left, right = st.columns([3.2, 1.8], vertical_alignment="center")
    with left:
        header_dashboard()
    with right:
        nav_home, nav_logout = st.columns(2, gap="small")
        with nav_home:
            if st.button("Home", key="teacher_home_btn", width="stretch"):
                _go_home()
        with nav_logout:
            if st.button("Logout", key="teacher_logout_btn", width="stretch"):
                _go_home()

    st.title(f"Welcome, {u.get('name', 'Teacher')}")
    _show_flash()

    stats = teacher_overview_stats(u["teacher_id"])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Subjects", stats["total_subjects"])
    m2.metric("Unique students", stats["unique_students"])
    m3.metric("Total enrollments", stats["total_enrollments"])
    m4.metric("Sessions held", stats["total_sessions"])

    tabs = st.tabs(["My subjects", "Create subject", "Attendance", "Records"])
    subjects = teacher_subjects(u["teacher_id"])

    with tabs[0]:
        if not subjects:
            st.info("No subjects yet. Create your first subject.")
        for s in subjects:
            summary = subject_attendance_summary(s["subject_id"])
            window = evaluate_attendance_window(s)
            with st.container(border=True):
                head_left, head_right = st.columns([3.4, 1.6], vertical_alignment="center")
                with head_left:
                    st.subheader(s["name"])
                    st.markdown(
                        f"<div class='code-badges'>"
                        f"<span class='code-badge subject-code'>Subject Code: <strong>{html.escape(str(s['subject_code']))}</strong></span>"
                        f"<span class='code-badge join-code'>Join Code: <strong>{html.escape(str(s.get('join_code', '')))}</strong></span>"
                        f"<span class='code-badge section-tag'>Section: <strong>{html.escape(str(s.get('section', 'N/A')))}</strong></span>"
                        f"<span class='code-badge schedule-tag'>Class: <strong>{html.escape(window['class_label'])}</strong></span>"
                        f"<span class='code-badge schedule-tag'>Present Window: <strong>{html.escape(window['window_label'])}</strong></span>"
                        f"{_window_pill_html(window)}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                with head_right:
                    act_sched, act_del = st.columns(2, gap="small")
                    with act_sched:
                        with st.popover("Schedule", width="stretch"):
                            cur_start = parse_hhmm(s.get("class_start_time", "09:00"))
                            cur_end = parse_hhmm(s.get("class_end_time", "10:00"))
                            cur_grace = int(s.get("grace_minutes", 10))
                            new_start = st.time_input(
                                "Class start",
                                value=cur_start,
                                key=f"sched_start_{s['subject_id']}",
                            )
                            new_end = st.time_input(
                                "Class end",
                                value=cur_end,
                                key=f"sched_end_{s['subject_id']}",
                            )
                            new_grace = st.number_input(
                                "Present window (minutes)",
                                min_value=1,
                                max_value=180,
                                value=cur_grace,
                                step=1,
                                key=f"sched_grace_{s['subject_id']}",
                            )
                            if st.button(
                                "Save schedule",
                                key=f"save_sched_{s['subject_id']}",
                                type="primary",
                                width="stretch",
                            ):
                                try:
                                    update_subject_schedule(
                                        s["subject_id"],
                                        u["teacher_id"],
                                        new_start.strftime("%H:%M"),
                                        new_end.strftime("%H:%M"),
                                        int(new_grace),
                                    )
                                    _set_flash(
                                        "success",
                                        f"Updated schedule for '{s['name']}' ({s['subject_code']}).",
                                    )
                                    st.rerun()
                                except Exception as exc:
                                    st.error(str(exc))
                    with act_del:
                        with st.popover("Delete", width="stretch"):
                            st.warning(
                                f"Delete **{s['name']} ({s['subject_code']})**? "
                                "This also removes its enrollments and attendance records."
                            )
                            if st.button(
                                "Confirm delete",
                                key=f"confirm_del_{s['subject_id']}",
                                type="primary",
                                width="stretch",
                            ):
                                deleted = delete_subject(s["subject_id"], u["teacher_id"])
                                if deleted:
                                    active = st.session_state.get("active_session")
                                    if active and active.get("subject_id") == s["subject_id"]:
                                        st.session_state.pop("active_session", None)
                                    _set_flash(
                                        "success",
                                        f"Deleted subject '{s['name']}' ({s['subject_code']}).",
                                    )
                                else:
                                    _set_flash(
                                        "error",
                                        "Subject could not be deleted or was already removed.",
                                    )
                                st.rerun()

                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Total students", summary["total_students"])
                c2.metric("Sessions", summary["total_sessions"])
                c3.metric("Present / Marks", f"{summary['present_marks']} / {summary['total_marks']}")
                c4.metric(
                    "Avg attendance",
                    f"{summary['attendance_rate']}%" if summary["attendance_rate"] is not None else "N/A",
                )

                if summary["students"]:
                    st.dataframe(
                        _student_attendance_df(summary["students"]),
                        width="stretch",
                        hide_index=True,
                    )
                else:
                    st.caption(f"No students enrolled yet. Share join code `{s.get('join_code', '')}`.")

    with tabs[1]:
        form_ver = st.session_state.get("create_subject_form_ver", 0)
        with st.form(f"create_subject_form_{form_ver}", clear_on_submit=True):
            name = st.text_input("Subject name", key=f"subj_name_{form_ver}")
            code = st.text_input("Subject code", key=f"subj_code_{form_ver}")
            section = st.text_input("Section", value="N/A", key=f"subj_section_{form_ver}")
            t1, t2, t3 = st.columns(3)
            with t1:
                class_start = st.time_input(
                    "Class start time",
                    value=dt_time(9, 0),
                    key=f"subj_start_{form_ver}",
                )
            with t2:
                class_end = st.time_input(
                    "Class end time",
                    value=dt_time(10, 0),
                    key=f"subj_end_{form_ver}",
                )
            with t3:
                grace_minutes = st.number_input(
                    "Attendance window (min)",
                    min_value=1,
                    max_value=180,
                    value=10,
                    step=1,
                    key=f"subj_grace_{form_ver}",
                    help="Example: 9:00 AM class with 10 min window accepts Present from 9:00–9:10 AM; outside that is Absent automatically.",
                )
            submitted = st.form_submit_button("Create subject", type="primary")
        if submitted:
            if not name.strip() or not code.strip():
                st.warning("Subject name and code are required.")
            else:
                try:
                    s = create_subject(
                        u["teacher_id"],
                        code,
                        name,
                        section,
                        class_start_time=class_start.strftime("%H:%M"),
                        class_end_time=class_end.strftime("%H:%M"),
                        grace_minutes=int(grace_minutes),
                    )
                    w = evaluate_attendance_window(s)
                    st.session_state["create_subject_form_ver"] = form_ver + 1
                    _set_flash(
                        "success",
                        f"Subject created: {s['name']} ({s['subject_code']}) — "
                        f"Join code: {s['join_code']} | Window: {w['window_label']}",
                    )
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not create subject: {e}")

    with tabs[2]:
        if not subjects:
            st.info("Create a subject first.")
        else:
            labels = {
                f"{s['name']} ({s['subject_code']}) — {s['section']} [{s['join_code']}]": s
                for s in subjects
            }
            selected = st.selectbox("Choose subject", list(labels))
            subject = labels[selected]
            window = evaluate_attendance_window(subject)
            _render_schedule_banner(window)

            if window["status"] == "closed":
                if st.button(
                    "Mark unrecorded students absent today",
                    key=f"auto_absent_{subject['subject_id']}",
                ):
                    try:
                        count = mark_unrecorded_absent_today(subject["subject_id"], u["teacher_id"])
                        st.success(f"Marked {count} unrecorded student(s) as Absent for today.")
                    except Exception as exc:
                        st.error(str(exc))

            allow_override = False
            if not window["is_open"]:
                allow_override = st.checkbox(
                    "Teacher override (allow marking Present outside the attendance window)",
                    value=False,
                    key=f"override_{subject['subject_id']}",
                )

            mode = st.radio(
                "Attendance method",
                ["Manual", "Face recognition", "Voice recognition"],
                horizontal=True,
            )
            if mode == "Manual":
                roster = subject_students(subject["subject_id"])
                if not roster:
                    st.info(f"No students enrolled yet. Share join code `{subject['join_code']}`.")
                else:
                    if st.button("Start manual session", type="primary"):
                        st.session_state.active_session = create_attendance_session(
                            subject["subject_id"], u["teacher_id"], "manual"
                        )
                    session = st.session_state.get("active_session")
                    if session and session["subject_id"] == subject["subject_id"]:
                        for student in roster:
                            present = st.checkbox(
                                student["name"],
                                key=f"manual_{session['id']}_{student['student_id']}",
                            )
                            if st.button(
                                f"Save {student['name']}",
                                key=f"manual_save_{session['id']}_{student['student_id']}",
                            ):
                                live_win = evaluate_attendance_window(subject)
                                effective_present = bool(present) and (
                                    live_win["is_open"] or allow_override
                                )
                                mark_attendance(
                                    session["id"],
                                    subject["subject_id"],
                                    student["student_id"],
                                    effective_present,
                                    "manual",
                                )
                                if present and not effective_present:
                                    st.warning(
                                        f"Saved {student['name']} as **Absent** automatically — "
                                        f"outside attendance window ({live_win['window_label']})."
                                    )
                                else:
                                    st.success(
                                        f"Saved {student['name']} as "
                                        f"{'Present' if effective_present else 'Absent'}."
                                    )
            elif mode == "Face recognition":
                photo = st.file_uploader(
                    "Upload one student's face photo",
                    type=["jpg", "jpeg", "png"],
                    key="face_att",
                )
                if st.button("Identify and mark present", type="primary", key="face_mark"):
                    try:
                        query = extract_face_embedding(photo) if photo else None
                        if query is None:
                            st.warning("Upload a photo first.")
                        else:
                            roster = subject_student_biometrics(subject["subject_id"])
                            matches = [
                                x
                                for x in roster
                                if x.get("face_embedding")
                                and compare_faces(query, x["face_embedding"])
                            ]
                            if len(matches) == 1:
                                live_win = evaluate_attendance_window(subject)
                                effective_present = live_win["is_open"] or allow_override
                                session = create_attendance_session(
                                    subject["subject_id"], u["teacher_id"], "face"
                                )
                                mark_attendance(
                                    session["id"],
                                    subject["subject_id"],
                                    matches[0]["student_id"],
                                    effective_present,
                                    "face",
                                )
                                if effective_present:
                                    st.success(f"Matched {matches[0]['name']} and marked Present.")
                                else:
                                    st.warning(
                                        f"Matched {matches[0]['name']}, but marked **Absent** automatically — "
                                        f"outside attendance window ({live_win['window_label']})."
                                    )
                            elif len(matches) > 1:
                                st.error("Ambiguous match. Do not mark automatically.")
                            else:
                                st.warning("No matching enrolled face found.")
                    except Exception as e:
                        st.error(str(e))
            else:
                audio = st.file_uploader(
                    "Upload one student's voice recording (WAV)",
                    type=["wav"],
                    key="voice_att",
                )
                if st.button("Identify voice and mark present", type="primary", key="voice_mark"):
                    try:
                        query = extract_voice_embedding(audio) if audio else None
                        if query is None:
                            st.warning("Upload a WAV recording first.")
                        else:
                            roster = subject_student_biometrics(subject["subject_id"])
                            matches = [
                                x
                                for x in roster
                                if x.get("voice_embedding")
                                and compare_voices(query, x["voice_embedding"])
                            ]
                            if len(matches) == 1:
                                live_win = evaluate_attendance_window(subject)
                                effective_present = live_win["is_open"] or allow_override
                                session = create_attendance_session(
                                    subject["subject_id"], u["teacher_id"], "voice"
                                )
                                mark_attendance(
                                    session["id"],
                                    subject["subject_id"],
                                    matches[0]["student_id"],
                                    effective_present,
                                    "voice",
                                )
                                if effective_present:
                                    st.success(f"Matched {matches[0]['name']} and marked Present.")
                                else:
                                    st.warning(
                                        f"Matched {matches[0]['name']}, but marked **Absent** automatically — "
                                        f"outside attendance window ({live_win['window_label']})."
                                    )
                            elif len(matches) > 1:
                                st.error("Ambiguous match. Do not mark automatically.")
                            else:
                                st.warning("No matching voice found.")
                    except Exception as e:
                        st.error(str(e))
                st.caption(
                    "This prototype identifies one uploaded speaker sample at a time. "
                    "It is not a live classroom microphone system."
                )

    with tabs[3]:
        if not subjects:
            st.info("No subjects yet.")
        else:
            labels = {
                f"{s['name']} ({s['subject_code']}) — {s['section']} [{s['join_code']}]": s
                for s in subjects
            }
            choice = st.selectbox("Records for subject", list(labels), key="record_subject")
            subject = labels[choice]
            summary = subject_attendance_summary(subject["subject_id"])

            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Total students", summary["total_students"])
            r2.metric("Sessions", summary["total_sessions"])
            r3.metric("Present / Marks", f"{summary['present_marks']} / {summary['total_marks']}")
            r4.metric(
                "Avg attendance",
                f"{summary['attendance_rate']}%" if summary["attendance_rate"] is not None else "N/A",
            )

            st.subheader("Student attendance summary")
            if summary["students"]:
                st.dataframe(
                    _student_attendance_df(summary["students"]),
                    width="stretch",
                    hide_index=True,
                )
            else:
                st.info("No students enrolled in this subject yet.")

            st.subheader("Attendance log")
            rows = attendance_for_subject(subject["subject_id"])
            if rows:
                st.dataframe(_attendance_log_df(rows), width="stretch", hide_index=True)
            else:
                st.info("No attendance records yet.")
