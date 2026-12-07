import streamlit as st
from src.components.header import header_dashboard
from src.ui.base_layout import style_background_dashboard, style_base_layout
from src.components.footer import footer_dashboard
from src.auth.login import login_student, register_student
from PIL import Image
import numpy as np

def student_screen():
    style_background_dashboard()
    style_base_layout()
   
    if "student_login_type" not in st.session_state or st.session_state.student_login_type == "login":
        student_screen_login()
    elif st.session_state.student_login_type == "faceid":
        student_screen_faceid()
    elif st.session_state.student_login_type == "register":
        student_screen_register()


def student_screen_login():
    c1, c2 = st.columns(2, vertical_alignment='center', gap='xxlarge')
    with c1:
        header_dashboard()
    with c2:
        if st.button("Go back to Home", type='secondary', key='studentbackbtn1', shortcut="control+backspace"):
            st.session_state['login_type'] = None
            st.rerun()

    st.header('Login using password', text_alignment='center')
    st.space()
    st.space()

    student_username = st.text_input("Enter username", placeholder='rahulsharma')

    student_pass = st.text_input("Enter password", type='password', placeholder="Enter password")

    st.divider()

    btnc1, btnc2 = st.columns(2)

    with btnc1:
        if st.button('Login', icon=':material/passkey:', shortcut='control+enter', width='stretch'):
            ok ,result =login_student(student_username,student_pass)
            if ok:
                st.session_state["student_user"]=result
                st.success(f"Welcome, {result['name']}!")
                st.rerun()
            else:
                st.error(result)

    with btnc2:
        if st.button('Register Instead', type="primary", icon=':material/passkey:', width='stretch'):
            st.session_state.student_login_type = "register"
            st.rerun()

    if st.button('Login using FaceID', type="tertiary", icon=':material/face:', width='stretch'):
        st.session_state.student_login_type = "faceid"
        st.rerun()

    footer_dashboard()




def student_screen_faceid():
    c1, c2 = st.columns(2, vertical_alignment='center', gap='xxlarge')
    with c1:
        header_dashboard()
    with c2:
        if st.button("Go back to Home", type='secondary', key='studentbackbtn_faceid', shortcut="control+backspace"):
            st.session_state['login_type'] = None
            st.rerun()

    st.header("Login with FaceID", text_alignment='center')
    st.space()
    photo_source=st.camera_input("Position your face in the center")
    if  photo_source:
        np.array(Image.open(photo_source))
        
    if st.button("Login with Password", type="tertiary", icon=':material/passkey:', width='stretch'):
        st.session_state.student_login_type = "login"
        st.rerun()

    footer_dashboard()


def student_screen_register():
    style_background_dashboard()
    c1, c2 = st.columns(2, vertical_alignment='center', gap='xxlarge')
    with c1:
        header_dashboard()
    with c2:
        if st.button("Go back to Home", type='secondary', key='studentbackbtn2', shortcut="control+backspace"):
            st.session_state['login_type'] = None
            st.rerun()

    st.header('Register your student profile')

    st.space()
    st.space()

    student_username = st.text_input("Enter username", placeholder='rahulsharma')

    student_name = st.text_input("Enter name", placeholder='Rahul Sharma')

    student_pass = st.text_input("Enter password", type='password', placeholder="Enter password")

    student_pass_confirm = st.text_input("Confirm your password", type='password', placeholder="Enter password")

    st.divider()

    btnc1, btnc2 = st.columns(2)

    with btnc1:
        if st.button('Register now', type="primary", icon=':material/passkey:', shortcut='control+enter', width='stretch'):
          ok ,result=register_student(student_username,student_name,student_pass,student_pass_confirm)
          if ok:
              st.success(result)
              st.session_state.student_login_type="FaceID"
              st.rerun()

    with btnc2:
        if st.button('Login Instead', type="secondary", icon=':material/passkey:', width='stretch'):
            st.session_state.student_login_type = "login"
            st.rerun()

    footer_dashboard()
