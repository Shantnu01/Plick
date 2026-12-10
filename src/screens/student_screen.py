import time
import numpy as np
from PIL import Image
import streamlit as st

from src.auth.login import login_student, register_student
from src.components.footer import footer_dashboard
from src.components.header import header_dashboard
import pandas as pd

from src.components.dialog_auto_enroll import auto_enroll_dialog
from src.components.dialog_enroll import enroll_subject_dialog

from src.components.subject_card import subject_card
from src.database.db import (
    enroll_student_by_id,
    get_available_subjects,
    get_student_attendance,
    get_student_subjects,
    save_student_embedding,
    save_student_voice_embedding,
)
from src.ui.base_layout import style_background_dashboard, style_base_layout
from utils.queue import enqueue_job, get_job_status
from utils.rate_limit import allow_request
from worker_tasks import (
    run_face_embed_job,
    run_faceid_login_job,
    run_student_biometrics_job,
    run_voice_embed_job,
)


# enqueue on RQ when Redis is configured, else run directly as fallback
def _run_student_task(job_key, spinner_text, func, *args):
    if not st.session_state.get(job_key):
        job_id = enqueue_job(func, *args)
        if not job_id:
            with st.spinner(spinner_text):
                return func(*args)
        st.session_state[job_key] = job_id
        st.rerun()
    return None


def _poll_student_task(job_key, spinner_text):
    job_id = st.session_state.get(job_key)
    if not job_id:
        return None
    polls_key = f"{job_key}_polls"
    status, result = get_job_status(job_id)
    if status == "running":
        polls = st.session_state.get(polls_key, 0) + 1
        if polls > 5:
            st.session_state.pop(job_key, None)
            st.session_state.pop(polls_key, None)
            st.error("Background task timed out. Please try again.")
            return None
        st.session_state[polls_key] = polls
        with st.spinner(f"{spinner_text} ({polls}/5)"):
            time.sleep(2)
            st.rerun()
    st.session_state.pop(job_key, None)
    st.session_state.pop(polls_key, None)
    if status == "done":
        return result
    st.error("Background task failed. Check your worker terminal.")
    return None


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

    t1, t2, t3, t4 = st.columns(4)
    with t1:
        b1 = "primary" if st.session_state.current_student_tab == "subjects" else "tertiary"
        if st.button("My Subjects", type=b1, width="stretch", icon=":material/book_ribbon:"):
            st.session_state.current_student_tab = "subjects"
            st.rerun()
    with t2:
        b2 = "primary" if st.session_state.current_student_tab == "browse" else "tertiary"
        if st.button("Browse Subjects", type=b2, width="stretch", icon=":material/explore:"):
            st.session_state.current_student_tab = "browse"
            st.rerun()
    with t3:
        b3 = "primary" if st.session_state.current_student_tab == "biometrics" else "tertiary"
        if st.button("Face & Voice", type=b3, width="stretch", icon=":material/face:"):
            st.session_state.current_student_tab = "biometrics"
            st.rerun()
    with t4:
        b4 = "primary" if st.session_state.current_student_tab == "profile" else "tertiary"
        if st.button("My Profile", type=b4, width="stretch", icon=":material/person:"):
            st.session_state.current_student_tab = "profile"
            st.rerun()

    st.divider()

    if st.session_state.get("pending_join_code"):
        auto_enroll_dialog(st.session_state["pending_join_code"])

    if st.session_state.current_student_tab == "subjects":
        student_tab_subjects(student)
    elif st.session_state.current_student_tab == "browse":
        student_tab_browse_subjects(student)
    elif st.session_state.current_student_tab == "biometrics":
        student_tab_biometrics(student)
    else:
        student_tab_profile(student)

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


def student_tab_browse_subjects(student):
    st.header(f"Subjects for Class {student.get('class', '-')}-{student.get('section', '-')}")
    available = get_available_subjects(student.get("class"), student.get("section"))

    if not available:
        st.info("No subjects found for your class and section yet.")
        return

    enrolled_ids = set(student.get("subject_ids") or [])
    for sub in available:
        teacher_name = (sub.get("teachers") or {}).get("name", "-")
        slots = sub.get("subject_slots") or []
        slot_text = ", ".join(f"Day {sl['day_order']} ({sl['time_slot']})" for sl in slots) or "No slots yet"
        stats = [
            ("👨‍🏫", "Teacher", teacher_name),
            ("📅", "Schedule", slot_text),
        ]

        is_enrolled = sub["subject_id"] in enrolled_ids

        def join_btn(s=sub, joined=is_enrolled):
            if joined:
                st.button("Enrolled ✅", key=f"joined_{s['subject_id']}", disabled=True, width="stretch")
            else:
                if st.button("Join Subject", key=f"join_{s['subject_id']}", type="primary", icon=":material/add:", width="stretch"):
                    ok, res = enroll_student_by_id(student["student_id"], s["subject_id"])
                    if ok:
                        st.session_state["student_data"]["subject_ids"] = res
                        st.success(f"Joined {s['name']}!")
                        st.rerun()
                    else:
                        st.error(res)

        subject_card(name=sub["name"], code=sub["code"], section=sub["section"], stats=stats, footer_callback=join_btn)


def student_tab_profile(student):
    st.header("My Profile")
    with st.container(border=True):
        c1, c2 = st.columns(2)
        with c1:
            st.metric("Name", student.get("name", "-"))
            st.metric("Class", student.get("class", "-"))
            st.metric("Roll No / ID", student.get("roll_no") or student.get("student_id", "-"))
        with c2:
            st.metric("Username", student.get("username", "-"))
            st.metric("Section", student.get("section", "-"))
            st.metric("Enrolled Subjects", len(student.get("subject_ids") or []))


def student_tab_biometrics(student):
    st.header("Update Face & Voice")

    face_photo = st.camera_input("Update FaceID photo", key="dash_face")
    if st.button("Save New Face", type="primary", disabled=not face_photo):
        res = _run_student_task("active_face_upd", "Updating FaceID...", run_face_embed_job, face_photo.getvalue())
        if res is not None:
            ok, data = res
            if ok:
                save_student_embedding(student["username"], data)
                st.success("FaceID updated!")
            else:
                st.error(data)

    upd_face_res = _poll_student_task("active_face_upd", "Updating FaceID in background...")
    if upd_face_res is not None:
        ok, data = upd_face_res
        if ok:
            save_student_embedding(student["username"], data)
            st.success("FaceID updated!")
        else:
            st.error(data)

    st.divider()

    st.info(f'🎙️ Voice script — please say clearly: **"My name is {student["name"]}, roll number [Your Roll No], present."**')
    voice_audio = st.audio_input("Update Voice (max 10 sec)", key="dash_voice")
    if st.button("Save New Voice", type="secondary", disabled=not voice_audio):
        res = _run_student_task("active_voice_upd", "Updating Voice...", run_voice_embed_job, voice_audio.getvalue())
        if res is not None:
            ok, data = res
            if ok:
                save_student_voice_embedding(student["username"], data)
                st.success("Voice updated!")
            else:
                st.error(data)

    upd_voice_res = _poll_student_task("active_voice_upd", "Updating Voice in background...")
    if upd_voice_res is not None:
        ok, data = upd_voice_res
        if ok:
            save_student_voice_embedding(student["username"], data)
            st.success("Voice updated!")
        else:
            st.error(data)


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
    if photo_source and not st.session_state.get("active_faceid_job"):
        if not allow_request("faceid_login", limit=10, window_sec=60):
            st.error("Too many FaceID attempts. Please wait 1 minute.")
        else:
            res = _run_student_task("active_faceid_job", "AI is scanning...", run_faceid_login_job, photo_source.getvalue())
            if res is not None:
                st.session_state["faceid_result"] = res

    polled = _poll_student_task("active_faceid_job", "AI is scanning in background...")
    if polled is not None:
        st.session_state["faceid_result"] = polled

    faceid_res = st.session_state.pop("faceid_result", None)
    if faceid_res is not None:
        kind, payload = faceid_res
        if kind == "warn":
            st.warning(payload)
        elif kind == "ok":
            st.session_state["is_logged_in"] = True
            st.session_state["user_role"] = "student"
            st.session_state["student_data"] = payload
            st.toast(f"Welcome back, {payload['name']}!")
            time.sleep(1)
            st.rerun()
        else:
            st.error(payload)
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
            else:
                st.session_state["reg_form_data"] = (
                    student_username,
                    student_name,
                    student_pass,
                    student_pass_confirm,
                    int(student_class),
                    student_section,
                )
                res = _run_student_task(
                    "active_reg_job",
                    "Processing Face & Voice...",
                    run_student_biometrics_job,
                    face_photo.getvalue(),
                    voice_audio.getvalue(),
                )
                if res is not None:
                    st.session_state["reg_bio_result"] = res

    polled_reg = _poll_student_task("active_reg_job", "Processing Face & Voice in background...")
    if polled_reg is not None:
        st.session_state["reg_bio_result"] = polled_reg

    bio_res = st.session_state.pop("reg_bio_result", None)
    if bio_res is not None:
        ok_bio, payload = bio_res
        if not ok_bio:
            st.error(payload)
        else:
            u, n, p, cp, cls, sec = st.session_state.pop("reg_form_data")
            ok, result = register_student(u, n, p, cp, student_class=cls, section=sec)
            if ok:
                face_emb, voice_emb = payload
                clean_username = u.strip()
                save_student_embedding(clean_username, face_emb)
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