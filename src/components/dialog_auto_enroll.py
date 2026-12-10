import streamlit as st
from src.database.db import enroll_student_by_code


# auto-enroll popup when student scans a subject QR link (used in student_screen.py)
@st.dialog("Auto Enroll")
def auto_enroll_dialog(code):
    student = st.session_state["student_data"]
    st.write(f"You scanned a QR code to join **{code}**.")

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Join Subject", type="primary", width="stretch"):
            ok, res = enroll_student_by_code(
                student["student_id"],
                student["class"],
                student["section"],
                code,
            )
            st.session_state.pop("pending_join_code", None)
            st.query_params.clear()
            if ok:
                st.session_state["student_data"]["subject_ids"] = res
                st.success(f"Enrolled in {code}!")
                st.rerun()
            else:
                st.error(res)
    with c2:
        if st.button("Cancel", type="secondary", width="stretch"):
            st.session_state.pop("pending_join_code", None)
            st.query_params.clear()
            st.rerun()
