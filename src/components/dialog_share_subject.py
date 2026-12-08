import io
import segno
import streamlit as st


# popup showing subject code + QR for students to join (used in teacher_screen.py)
@st.dialog("Share Subject")
def share_subject_dialog(name, code):
    st.subheader(name)
    st.write("Share this code or QR with your students so they can enroll:")
    st.code(code)

    buf = io.BytesIO()
    segno.make(code).save(buf, kind="png", scale=6)
    st.image(buf.getvalue(), caption=f"QR Code for {code}", width=220)
