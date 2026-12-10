import streamlit as st
from src.pipelines.voice_pipeline import is_audio_valid, process_bulk_audio
from utils.rate_limit import allow_request
from worker_tasks import  run_voice_scan_job
from utils.queue import enqueue_job

# popup for voice roll-call attendance (used in teacher_screen.py)
@st.dialog("Voice Attendance")
def voice_attendance_dialog(sub, slot, att_date, editor_key):
    st.write(f"**{sub['name']}** — Class {sub['class']}-{sub['section']}")
    audio = st.audio_input("Record class voice attendance (max 60 sec)")

    if st.button("Scan Voice", type="primary", disabled=not audio, width="stretch"):
        teacher_id = st.session_state.teacher_data["teacher_id"]
        audio_bytes = audio.getvalue()
        if not allow_request(f"scan:{teacher_id}", limit=10, window_sec=60):
            st.error("Too many scan requests. Please wait 1 minute.")
        elif not is_audio_valid(audio_bytes, max_seconds=60):
            st.error("Voice recording must be 60 seconds or less.")

        
        else:
            with st.spinner("Scanning voice..."):
                job = enqueue_job(run_voice_scan_job,audio_bytes,sub["class"], sub["section"], sub["subject_id"])
                if job:
                    st.session_state["active_voice_job"] = job
                    st.rerun()
                
                else:
                    found_ids = process_bulk_audio(audio_bytes, sub["class"], sub["section"], sub["subject_id"])
                    present_set = st.session_state.setdefault("present_set", set())
                    present_set.update(found_ids)
                    st.session_state.pop(editor_key, None)
                    st.session_state["scan_remark"] = f"Matched {len(found_ids)} student(s) by voice."
                    st.rerun()
