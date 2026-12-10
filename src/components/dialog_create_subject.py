import streamlit as st
from src.database.teacher_db import create_subject


# popup to create a new subject (used in teacher_screen.py)
@st.dialog("Create New Subject")
def create_subject_dialog(teacher_id):
    name = st.text_input("Subject Name", placeholder="Mathematics")
    c1, c2 = st.columns(2)
    with c1:
        student_class = st.number_input("Class", min_value=1, max_value=12, step=1)
    with c2:
        section = st.text_input("Section", placeholder="A")

    st.caption("A unique 6-character subject code will be generated automatically.")

    if st.button("Create Subject", type="primary", width="stretch"):
        if not name.strip() or not section.strip():
            st.error("Subject name and section are required.")
        else:
            ok, res = create_subject(teacher_id, name, int(student_class), section)
            if ok:
                created_code = res[0]["code"] if res else ""
                st.success(f"Subject Created! Code: {created_code}")
                st.rerun()
            else:
                st.error(res)
