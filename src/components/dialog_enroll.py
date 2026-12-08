import streamlit as st
from src.database.db import enroll_student_by_code


# popup for student to join a subject by code (used in student_screen.py)
@st.dialog("Join a Subject")
def enroll_subject_dialog():
    student = st.session_state["student_data"]
    code = st.text_input("Enter Subject Code", placeholder="MATH101")

    if st.button("Join Subject", type="primary", width="stretch"):
        if not code.strip():
            st.error("Please enter a subject code.")
            return

        ok, res = enroll_student_by_code(
            student["student_id"],
            student["class"],
            student["section"],
            code,
        )
        if ok:
            st.session_state["student_data"]["subject_ids"] = res
            st.success("Enrolled successfully!")
            st.rerun()
        else:
            st.error(res)
