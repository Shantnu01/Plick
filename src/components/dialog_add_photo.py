from PIL import Image
import streamlit as st


# popup to upload or capture up to 5 classroom photos (used in teacher_screen.py)
@st.dialog("Add Classroom Photos")
def add_photos_dialog():
    imgs = st.session_state.setdefault("attendance_images", [])
    remaining = 5 - len(imgs)

    if remaining <= 0:
        st.warning("Maximum 5 photos reached. Clear photos to add new ones.")
        return

    tab1, tab2 = st.tabs(["Upload Photos", "Take Photo"])

    with tab1:
        uploaded = st.file_uploader(
            f"Upload up to {remaining} photo(s) (max 5MB each)",
            type=["jpg", "jpeg", "png"],
            accept_multiple_files=True,
        )
        if st.button("Add Uploaded Photos", type="primary", disabled=not uploaded, width="stretch"):
            if len(uploaded) > remaining:
                st.error(f"You can only add {remaining} more photo(s).")
            elif any(p.size > 5 * 1024 * 1024 for p in uploaded):
                st.error("Each photo must be 5 MB or smaller.")
            else:
                for p in uploaded:
                    imgs.append(Image.open(p).convert("RGB"))
                st.rerun()

    with tab2:
        cam = st.camera_input("Take a classroom photo")
        if st.button("Add Camera Photo", type="primary", disabled=not cam, width="stretch"):
            imgs.append(Image.open(cam).convert("RGB"))
            st.rerun()
