import html

import pandas as pd
import streamlit as st

from src.components.header import header_dashboard
from src.database.db import (
    attendance_for_subject,
    create_attendance_session,
    create_subject,
    delete_subject,
    mark_attendance,
    subject_attendance_summary,
    subject_student_biometrics,
    subject_students,
    teacher_overview_stats,
    teacher_subjects,
)
from src.pipelines.face_pipeline import compare_embeddings as compare_faces
from src.pipelines.face_pipeline import extract_face_embedding
from src.pipelines.voice_pipeline import compare_embeddings as compare_voices
from src.pipelines.voice_pipeline import extract_voice_embedding


def _logout():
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


def teacher_screen():
    u = st.session_state.user
    left, right = st.columns([4, 1], vertical_alignment="center")
    with left:
        header_dashboard()
    with right:
        if st.button("Logout", width="stretch"):
            _logout()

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
            with st.container(border=True):
                head_left, head_right = st.columns([4, 1], vertical_alignment="center")
                with head_left:
                    st.subheader(s["name"])
                    st.markdown(
                        f"<div class='code-badges'>"
                        f"<span class='code-badge subject-code'>Subject Code: <strong>{html.escape(str(s['subject_code']))}</strong></span>"
                        f"<span class='code-badge join-code'>Join Code: <strong>{html.escape(str(s.get('join_code', '')))}</strong></span>"
                        f"<span class='code-badge section-tag'>Section: <strong>{html.escape(str(s.get('section', 'N/A')))}</strong></span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                with head_right:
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
                                _set_flash("error", "Subject could not be deleted or was already removed.")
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
            submitted = st.form_submit_button("Create subject", type="primary")
        if submitted:
            if not name.strip() or not code.strip():
                st.warning("Subject name and code are required.")
            else:
                try:
                    s = create_subject(u["teacher_id"], code, name, section)
                    st.session_state["create_subject_form_ver"] = form_ver + 1
                    _set_flash(
                        "success",
                        f"Subject created: {s['name']} ({s['subject_code']}) — Join code: {s['join_code']}",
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
                                mark_attendance(
                                    session["id"],
                                    subject["subject_id"],
                                    student["student_id"],
                                    present,
                                    "manual",
                                )
                                st.success(
                                    f"Saved {student['name']} as {'Present' if present else 'Absent'}."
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
                                session = create_attendance_session(
                                    subject["subject_id"], u["teacher_id"], "face"
                                )
                                mark_attendance(
                                    session["id"],
                                    subject["subject_id"],
                                    matches[0]["student_id"],
                                    True,
                                    "face",
                                )
                                st.success(f"Matched {matches[0]['name']} and marked present.")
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
                                session = create_attendance_session(
                                    subject["subject_id"], u["teacher_id"], "voice"
                                )
                                mark_attendance(
                                    session["id"],
                                    subject["subject_id"],
                                    matches[0]["student_id"],
                                    True,
                                    "voice",
                                )
                                st.success(f"Matched {matches[0]['name']} and marked present.")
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
                st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
            else:
                st.info("No attendance records yet.")
