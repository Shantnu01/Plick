import streamlit as st


# reusable subject card matching SnapClass UI (used in teacher_screen.py, student_screen.py)
def subject_card(name, code, section, stats=None, footer_callback=None):
    with st.container(border=True):
        st.markdown(f"### {name}")
        st.caption(f"Code: `{code}`  |  Section: `{section}`")

        if stats:
            cols = st.columns(len(stats))
            for idx, (icon, label, val) in enumerate(stats):
                with cols[idx]:
                    st.metric(f"{icon} {label}", val)

        if footer_callback:
            footer_callback()
