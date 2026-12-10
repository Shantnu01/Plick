import time
import streamlit as st

from src.screens.home_screen import home_screen
from src.screens.teacher_screen import teacher_screen
from src.screens.student_screen import student_screen
from src.ui.base_layout import style_base_layout


# auto-logout if user is inactive longer than timeout (used in main)
def check_session_timeout(minutes=30):
  logged_in = st.session_state.get("teacher_data") or st.session_state.get("student_data")
  if not logged_in:
    st.session_state.pop("last_active", None)
    return

  now = time.time()
  last = st.session_state.get("last_active")
  if last and (now - last) > (minutes * 60):
    st.session_state.pop("teacher_data", None)
    st.session_state.pop("student_data", None)
    st.session_state.pop("last_active", None)
    st.session_state["teacher_login_type"] = "login"
    st.session_state["student_login_type"] = "login"
    st.warning("Session expired due to inactivity. Please log in again.")
    return

  st.session_state["last_active"] = now


def main():
  style_base_layout()
  check_session_timeout(minutes=30)

  # handle QR auto-enroll links like ?join=MATH101
  join_code = st.query_params.get("join")
  if join_code:
    st.session_state["pending_join_code"] = join_code
    st.session_state["login_type"] = "student"

  if 'login_type' not in st.session_state:
    st.session_state['login_type']=None

  match st.session_state['login_type']:
    case 'teacher':
      teacher_screen()
    case 'student':
      student_screen()
    case None:
      home_screen()

main()
