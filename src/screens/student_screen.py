import time
import numpy as np
from PIL import Image
import streamlit as st

from src.auth.login import login_student, register_student
from src.components.footer import footer_dashboard
from src.components.header import header_dashboard
import pandas as pd

from src.components.dialog_enroll import enroll_subject_dialog

from src.components.subject_card import subject_card
from src.database.db import (
    find_student_by_face,
    get_student_attendance,
    get_student_by_username,
    get_student_subjects,
    save_student_embedding,
    save_student_voice_embedding,
)
from src.pipelines.face_pipeline import get_face_embedding, match_face
from src.pipelines.voice_pipeline import get_voice_embedding, is_audio_valid
from src.ui.base_layout import style_background_dashboard, style_base_layout


def student_screen():
    style_background_dashboard()
    style_base_layout()

    if st.session_state.get("student_data"):
        student_dashboard()
    elif "student_login_type" not in st.session_state or st.session_state.student_login_type == "login":
        student_screen_login()
    elif st.session_state.student_login_type == "faceid":
        student_screen_faceid()
    elif st.session_state.student_login_type == "register":
        student_screen_register()


def student_dashboard():
    student = st.session_state["student_data"]
    c1, c2 = st.columns(2, vertical_alignment="center", gap="xxlarge")
    with c1:
        header_dashboard()
    with c2:
        st.subheader(f"Welcome, {student['name']}")
        if st.button("Logout", type="secondary", key="student_logout_btn", shortcut="control+backspace"):
            del st.session_state["student_data"]
            st.session_state.student_login_type = "login"
            st.rerun()

    st.space()

    if "current_student_tab" not in st.session_state:
        st.session_state.current_student_tab = "subjects"

    t1, t2 = st.columns(2)
    with t1:
        b1 = "primary" if st.session_state.current_student_tab == "subjects" else "tertiary"
        if st.button("My Subjects & Attendance", type=b1, width="stretch", icon=":material/book_ribbon:"):
            st.session_state.current_student_tab = "subjects"
            st.rerun()
    with t2:
        b2 = "primary" if st.session_state.current_student_tab == "biometrics" else "tertiary"
        if st.button("Update Face & Voice", type=b2, width="stretch", icon=":material/face:"):
            st.session_state.current_student_tab = "biometrics"
            st.rerun()

    st.divider()

    if st.session_state.current_student_tab == "subjects":
        student_tab_subjects(student)
    else:
        student_tab_biometrics(student)

    footer_dashboard()


def student_tab_subjects(student):
    c1, c2 = st.columns(2, vertical_alignment="center")
    with c1:
        st.header("My Subjects")
    with c2:
        if st.button("Join Subject", type="primary", icon=":material/add:", width="stretch"):
            enroll_subject_dialog()

    subjects = get_student_subjects(student.get("subject_ids") or [])
    records = get_student_attendance(student["student_id"])

    if not subjects:
        st.info("You haven't joined any subjects yet. Click Join Subject above!")
        return

    for sub in subjects:
        sub_logs = [r for r in records if r["subject_id"] == sub["subject_id"]]
        total = len(sub_logs)
        present = sum(1 for r in sub_logs if r["is_present"])
        pct = f"{round((present / total) * 100)}%" if total else "0%"

        stats = [
            ("✅", "Present", present),
            ("📅", "Total Classes", total),
            ("📊", "Attendance", pct),
        ]
        subject_card(name=sub["name"], code=sub["code"], section=sub["section"], stats=stats)

    if records:
        st.divider()
        st.subheader("Attendance History")
        rows = [
            {
                "Date": r["attendance_date"],
                "Subject": (r.get("subjects") or {}).get("name", "-"),
                "Code": (r.get("subjects") or {}).get("code", "-"),
                "Status": "✅ Present" if r["is_present"] else "❌ Absent",
            }
            for r in records
        ]
        df = pd.DataFrame(rows).sort_values(by="Date", ascending=False)
        st.dataframe(df, width="stretch", hide_index=True)


def student_tab_biometrics(student):
    st.header("Update Face & Voice")

    face_photo = st.camera_input("Update FaceID photo", key="dash_face")
    if st.button("Save New Face", type="primary", disabled=not face_photo):
        img = np.array(Image.open(face_photo).convert("RGB"))
        faces = get_face_embedding(img)
        if len(faces) == 1:
            save_student_embedding(student["username"], faces[0])
            st.success("FaceID updated!")
        else:
            st.error("Please show exactly 1 face in the photo.")

    st.divider()

    st.info(f'🎙️ Voice script — please say clearly: **"My name is {student["name"]}, roll number [Your Roll No], present."**')
    voice_audio = st.audio_input("Update Voice (max 10 sec)", key="dash_voice")
    if st.button("Save New Voice", type="secondary", disabled=not voice_audio):
        voice_bytes = voice_audio.getvalue()
        if not is_audio_valid(voice_bytes, max_seconds=10):
            st.error("Voice recording must be 10 seconds or less.")
        else:
            emb = get_voice_embedding(voice_bytes)
            if emb is not None:
                save_student_voice_embedding(student["username"], emb)
                st.success("Voice updated!")


def student_screen_login():
    c1, c2 = st.columns(2, vertical_alignment="center", gap="xxlarge")
    with c1:
        header_dashboard()
    with c2:
        if st.button("Go back to Home", type="secondary", key="studentbackbtn1", shortcut="control+backspace"):
            st.session_state["login_type"] = None
            st.rerun()

    st.header("Login using password", text_alignment="center")
    st.space()
    st.space()

    student_username = st.text_input("Enter username", placeholder="rahulsharma")
    student_pass = st.text_input("Enter password", type="password", placeholder="Enter password")

    st.divider()

    btnc1, btnc2 = st.columns(2)

    with btnc1:
        if st.button("Login", icon=":material/passkey:", shortcut="control+enter", width="stretch"):
            ok, result = login_student(student_username, student_pass)
            if ok:
                st.session_state["student_data"] = result
                st.success(f"Welcome, {result['name']}!")
                st.rerun()
            else:
                st.error(result)

    with btnc2:
        if st.button("Register Instead", type="primary", icon=":material/passkey:", width="stretch"):
            st.session_state.student_login_type = "register"
            st.rerun()

    if st.button("Login using FaceID", type="tertiary", icon=":material/face:", width="stretch"):
        st.session_state.student_login_type = "faceid"
        st.rerun()

    footer_dashboard()


def student_screen_faceid():
    c1, c2 = st.columns(2, vertical_alignment="center", gap="xxlarge")
    with c1:
        header_dashboard()
    with c2:
        if st.button("Go back to Home", type="secondary", key="studentbackbtn_faceid", shortcut="control+backspace"):
            st.session_state["login_type"] = None
            st.rerun()

    st.header("Login with FaceID", text_alignment="center")
    st.space()

    

    photo_source = st.camera_input("Position your face in the center")
    if photo_source:
        img = np.array(Image.open(photo_source).convert("RGB"))

        with st.spinner("AI is scanning..."):
            faces = get_face_embedding(img)
            if len(faces) == 0:
                st.warning("Face not found.")
            elif len(faces) > 1:
                st.warning("Multiple faces found.")
            else:
                candidates = find_student_by_face(faces[0])
                student = match_face(candidates)

                if student:
                    st.session_state["is_logged_in"] = True
                    st.session_state["user_role"] = "student"
                    st.session_state["student_data"] = student
                    st.toast(f"Welcome back, {student['name']}!")
                    
                    full_student = get_student_by_username(student["username"]) or student
                    st.session_state["student_data"] = full_student
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("Face not recognized! You might be a new student.")
                    if st.button("Register Instead", type="primary", icon=":material/person_add:", width="stretch", key="faceid_register_btn"):
                        st.session_state.student_login_type = "register"
                        st.rerun()

    if st.button("Login with Password", type="tertiary", icon=":material/passkey:", width="stretch"):
        st.session_state.student_login_type = "login"
        st.rerun()

    footer_dashboard()


def student_screen_register():
    style_background_dashboard()
    c1, c2 = st.columns(2, vertical_alignment="center", gap="xxlarge")
    with c1:
        header_dashboard()
    with c2:
        if st.button("Go back to Home", type="secondary", key="studentbackbtn2", shortcut="control+backspace"):
            st.session_state["login_type"] = None
            st.rerun()

    st.header("Register your student profile")
    st.space()
    st.space()

    student_username = st.text_input("Enter username", placeholder="rahulsharma")
    student_name = st.text_input("Enter name", placeholder="Rahul Sharma")

    c_cls, c_sec = st.columns(2)
    with c_cls:
        student_class = st.number_input("Enter class", min_value=1, max_value=12, step=1)
    with c_sec:
        student_section = st.text_input("Enter section", placeholder="A")

    student_pass = st.text_input("Enter password", type="password", placeholder="Enter password")
    student_pass_confirm = st.text_input("Confirm your password", type="password", placeholder="Enter password")

    st.divider()
    face_photo = st.camera_input("Take a photo for FaceID", key="reg_face")
    spoken_name = student_name.strip() or "Your Name"
    st.info(f'🎙️ Voice script — please say clearly: **"My name is {spoken_name}, roll number [Your Roll No], present."**')
    voice_audio = st.audio_input("Record your voice (max 10 sec)", key="reg_voice")
    st.divider()

    btnc1, btnc2 = st.columns(2)

    with btnc1:
        if st.button("Register now", type="primary", icon=":material/passkey:", shortcut="control+enter", width="stretch"):
            if not face_photo:
                st.error("Please take a photo for FaceID.")
            elif not voice_audio:
                st.error("Please record your voice.")
            elif not is_audio_valid(voice_audio.getvalue(), max_seconds=10):
                st.error("Voice recording must be 10 seconds or less.")
            else:
                img = np.array(Image.open(face_photo).convert("RGB"))
                faces = get_face_embedding(img)

                if len(faces) == 0:
                    st.error("No face detected in photo. Try again.")
                elif len(faces) > 1:
                    st.error("Multiple faces detected. Show only 1 face.")
                else:
                    voice_emb = get_voice_embedding(voice_audio.getvalue())
                    if voice_emb is None:
                        st.error("Could not process voice recording. Try again.")
                    else:
                        ok, result = register_student(
                            student_username,
                            student_name,
                            student_pass,
                            student_pass_confirm,
                            student_class=int(student_class),
                            section=student_section,
                        )
                        if ok:
                            clean_username = student_username.strip()
                            save_student_embedding(clean_username, faces[0])
                            save_student_voice_embedding(clean_username, voice_emb)
                            st.success(result)
                            st.session_state.student_login_type = "login"
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.error(result)

    with btnc2:
        if st.button("Login Instead", type="secondary", icon=":material/passkey:", width="stretch"):
            st.session_state.student_login_type = "login"
            st.rerun()

    footer_dashboard()