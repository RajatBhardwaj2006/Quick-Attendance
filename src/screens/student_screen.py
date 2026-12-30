import streamlit as st
import pandas as pd

from src.components.header import header_dashboard
from src.database.db import (
    enroll_student,
    student_subjects,
    attendance_for_student,
    save_embedding,
)
from src.pipelines.face_pipeline import extract_face_embedding
from src.pipelines.voice_pipeline import extract_voice_embedding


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

    left, right = st.columns([4, 1], vertical_alignment="center")
    with left:
        header_dashboard()
    with right:
        if st.button("Logout", use_container_width=True):
            st.session_state.user = None
            st.session_state.role = None
            st.session_state.page = "home"
            st.rerun()

    st.title(f"Welcome, {user.get('name', 'Student')}")
    join_tab, subjects_tab, history_tab, biometrics_tab = st.tabs(
        ["Join subject", "My subjects", "Attendance history", "Biometric enrollment"]
    )

    with join_tab:
        join_code = st.text_input("Enter subject joining code")
        if st.button("Join class", type="primary"):
            try:
                enroll_student(user["student_id"], join_code)
                st.success("Enrolled successfully.")
            except Exception as exc:
                st.error(f"Enrollment failed: {exc}")

    with subjects_tab:
        rows = student_subjects(user["student_id"])
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("You have not joined any subjects yet.")

    with history_tab:
        rows = attendance_for_student(user["student_id"])
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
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
