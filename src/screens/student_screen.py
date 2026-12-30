from datetime import datetime
import html

import pandas as pd
import streamlit as st

from src.components.header import header_dashboard
from src.database.db import (
    attendance_for_student,
    enroll_student,
    evaluate_attendance_window,
    mark_student_attendance_by_code,
    save_embedding,
    student_subjects,
)
from src.pipelines.face_pipeline import extract_face_embedding
from src.pipelines.voice_pipeline import extract_voice_embedding


def _go_home():
    st.session_state.user = None
    st.session_state.role = None
    st.session_state.page = "home"
    st.session_state.pop("active_session", None)
    st.session_state.pop("student_flash", None)
    st.rerun()


def _set_flash(kind: str, message: str):
    st.session_state["student_flash"] = (kind, message)


def _show_flash():
    flash = st.session_state.pop("student_flash", None)
    if not flash:
        return
    kind, message = flash
    if kind == "success":
        st.success(message)
        st.toast(message, icon="✅")
    elif kind == "warning":
        st.warning(message)
        st.toast(message, icon="⏰")
    elif kind == "error":
        st.error(message)
        st.toast(message, icon="⚠️")
    else:
        st.info(message)
        st.toast(message)


def _window_pill_html(window: dict) -> str:
    if window["status"] == "open":
        return "<span class='code-badge window-open'><strong>OPEN NOW</strong></span>"
    if window["status"] == "before":
        return "<span class='code-badge window-before'><strong>NOT STARTED</strong></span>"
    return "<span class='code-badge window-closed'><strong>CLOSED</strong></span>"


def _register_face(student_id):
    """Let the student upload a photo or capture one with the device camera."""
    face_source = st.radio(
        "Choose how to provide your face photo",
        ["Take a picture", "Upload a picture"],
        horizontal=True,
        key="face_source",
    )

    face_image = None
    if face_source == "Take a picture":
        face_image = st.camera_input(
            "Take a clear picture of your face",
            key="student_face_camera",
        )
    else:
        face_image = st.file_uploader(
            "Upload a clear face photo",
            type=["jpg", "jpeg", "png"],
            key="student_face_upload",
        )

    if face_image is not None:
        if st.button("Register face", key="save_face", type="primary"):
            try:
                embedding = extract_face_embedding(face_image)
                save_embedding("student", student_id, "face", embedding)
                st.success("Face registration completed successfully.")
            except Exception as exc:
                st.error(f"Could not register face: {exc}")


def _register_voice(student_id):
    """Let the student upload a WAV file or record voice in the application."""
    voice_source = st.radio(
        "Choose how to provide your voice sample",
        ["Record voice", "Upload audio"],
        horizontal=True,
        key="voice_source",
    )

    voice_audio = None
    if voice_source == "Record voice":
        st.caption("Record a clear sample in a quiet place. Aim for at least a few seconds.")
        voice_audio = st.audio_input(
            "Record your voice",
            sample_rate=16000,
            key="student_voice_recorder",
        )
    else:
        voice_audio = st.file_uploader(
            "Upload a voice sample (WAV)",
            type=["wav"],
            key="student_voice_upload",
        )

    if voice_audio is not None:
        st.audio(voice_audio)
        if st.button("Register voice", key="save_voice", type="primary"):
            try:
                embedding = extract_voice_embedding(voice_audio)
                save_embedding("student", student_id, "voice", embedding)
                st.success("Voice registration completed successfully.")
            except Exception as exc:
                st.error(f"Could not register voice: {exc}")


def student_screen():
    user = st.session_state.user

    left, right = st.columns([3.2, 1.8], vertical_alignment="center")
    with left:
        header_dashboard()
    with right:
        nav_home, nav_logout = st.columns(2, gap="small")
        with nav_home:
            if st.button("Home", key="student_home_btn", width="stretch"):
                _go_home()
        with nav_logout:
            if st.button("Logout", key="student_logout_btn", width="stretch"):
                _go_home()

    st.title(f"Welcome, {user.get('name', 'Student')}")
    _show_flash()

    enrolled = student_subjects(user["student_id"])
    mark_tab, join_tab, subjects_tab, history_tab, biometrics_tab = st.tabs(
        ["Mark attendance", "Join subject", "My subjects", "Attendance history", "Biometric enrollment"]
    )

    with mark_tab:
        now_local = datetime.now().astimezone()
        st.caption(f"Current local time: **{now_local.strftime('%I:%M %p · %d %b %Y')}**")
        if not enrolled:
            st.info("Join a subject first using the **Join subject** tab.")
        else:
            st.write(
                "Enter your **subject code** to mark today's attendance. "
                "You are marked **Present** only inside the class attendance window; "
                "outside that window you are marked **Absent** automatically."
            )
            # Show enrolled classes and their live window status
            for subj in enrolled:
                w = evaluate_attendance_window(subj, now=now_local)
                with st.container(border=True):
                    st.markdown(
                        f"**{html.escape(str(subj['name']))}**"
                        f"<div class='code-badges'>"
                        f"<span class='code-badge subject-code'>Subject Code: <strong>{html.escape(str(subj['subject_code']))}</strong></span>"
                        f"<span class='code-badge section-tag'>Section: <strong>{html.escape(str(subj.get('section', 'N/A')))}</strong></span>"
                        f"<span class='code-badge schedule-tag'>Class: <strong>{html.escape(w['class_label'])}</strong></span>"
                        f"<span class='code-badge schedule-tag'>Present Window: <strong>{html.escape(w['window_label'])}</strong></span>"
                        f"{_window_pill_html(w)}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

            # Check if multiple enrolled subjects share the same subject_code
            code_counts: dict[str, int] = {}
            for subj in enrolled:
                c = str(subj["subject_code"]).upper()
                code_counts[c] = code_counts.get(c, 0) + 1
            duplicate_codes = {c for c, n in code_counts.items() if n > 1}

            with st.form("student_mark_attendance_form", clear_on_submit=True):
                entered_code = st.text_input("Enter subject code (e.g. INT400)")
                selected_subject_id = None
                if duplicate_codes:
                    dup_options = {
                        f"{s['name']} ({s['subject_code']}) — {s['section']}": s["subject_id"]
                        for s in enrolled
                        if str(s["subject_code"]).upper() in duplicate_codes
                    }
                    chosen = st.selectbox(
                        "Section (if your code appears more than once)",
                        list(dup_options),
                    )
                    selected_subject_id = dup_options[chosen]
                mark_submitted = st.form_submit_button("Mark attendance", type="primary")

            if mark_submitted:
                try:
                    clean_entered = entered_code.strip().upper()
                    sid = selected_subject_id if clean_entered in duplicate_codes else None
                    result = mark_student_attendance_by_code(
                        user["student_id"],
                        entered_code,
                        subject_id=sid,
                    )
                    subj_name = result["subject"]["name"]
                    subj_code = result["subject"]["subject_code"]
                    w = result["window"]
                    if result["already_present"]:
                        _set_flash(
                            "info",
                            f"You are already marked Present today for {subj_name} ({subj_code}).",
                        )
                    elif result["present"]:
                        _set_flash(
                            "success",
                            f"Marked Present for {subj_name} ({subj_code}) at {w['now_label']}.",
                        )
                    else:
                        _set_flash(
                            "warning",
                            f"Marked Absent automatically for {subj_name} ({subj_code}) — "
                            f"attendance window was {w['window_label']} (checked in at {w['now_label']}).",
                        )
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with join_tab:
        join_code = st.text_input("Enter subject joining code")
        if st.button("Join class", type="primary"):
            try:
                enroll_student(user["student_id"], join_code)
                _set_flash("success", "Enrolled successfully.")
                st.rerun()
            except Exception as exc:
                st.error(f"Enrollment failed: {exc}")

    with subjects_tab:
        if enrolled:
            now_local = datetime.now().astimezone()
            subj_df = pd.DataFrame([
                {
                    "Subject": s["name"],
                    "Subject Code": s["subject_code"],
                    "Section": s.get("section", "N/A"),
                    "Class Time": evaluate_attendance_window(s, now=now_local)["class_label"],
                    "Attendance Window": evaluate_attendance_window(s, now=now_local)["window_label"],
                    "Status": evaluate_attendance_window(s, now=now_local)["status"].upper(),
                }
                for s in enrolled
            ])
            st.dataframe(subj_df, width="stretch", hide_index=True)
        else:
            st.info("You have not joined any subjects yet.")

    with history_tab:
        rows = attendance_for_student(user["student_id"])
        if rows:
            history_df = pd.DataFrame([
                {
                    "ID": r["id"],
                    "Time / Date": r["time_date"],
                    "Subject": r["subject_name"],
                    "Code": r["subject_code"],
                    "Status": "Present" if r["if_present"] else "Absent",
                    "Method": r["method"],
                }
                for r in rows
            ])
            st.dataframe(history_df, width="stretch", hide_index=True)
        else:
            st.info("No attendance records yet.")

    with biometrics_tab:
        st.warning(
            "Only register your own biometric samples and do so with informed consent. "
            "Face and voice embeddings are sensitive personal data."
        )

        face_tab, voice_tab = st.tabs(["Face registration", "Voice registration"])
        with face_tab:
            _register_face(user["student_id"])

        with voice_tab:
            _register_voice(user["student_id"])
