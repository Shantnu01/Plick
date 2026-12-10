import io
import segno
import streamlit as st


# popup showing subject code + QR link for auto-enroll (used in teacher_screen.py)
@st.dialog("Share Subject")
def share_subject_dialog(name, code):
    st.subheader(name)
    st.write("Share this code or QR with your students so they can enroll:")
    st.code(code)

    app_url = st.secrets.get("APP_URL", "https://plick-attend.streamlit.app").rstrip("/")
    join_url = f"{app_url}/?join={code}"

    buf = io.BytesIO()
    segno.make(join_url).save(buf, kind="png", scale=6)
    st.image(buf.getvalue(), caption=f"Scan QR to join {code}", width=220)
