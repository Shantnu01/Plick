import streamlit as st
from src.components.header import header_dashboard
from src.ui.base_layout import style_background_dashboard,style_base_layout
from src.components.footer import footer_dashboard
from src.auth.login import login_teacher, register_teacher


def teacher_screen():
    style_background_dashboard()
    style_base_layout()
    if st.session_state.get("teacher_user") and  st.session_state.teacher_login_type=="logged in":
        teacher_dashboard()
    elif "teacher_login_type" not in st.session_state or st.session_state.teacher_login_type == "login":
        teacher_screen_login()
    elif st.session_state.teacher_login_type == "register":
        teacher_screen_register()


    

def teacher_dashboard():
    style_background_dashboard()
    style_base_layout()
    header_dashboard()
    st.header("Hello teacher");


def teacher_screen_login():
    c1, c2 = st.columns(2, vertical_alignment='center', gap='xxlarge')
    with c1:
        header_dashboard()
    with c2:
        if st.button("Go back to Home", type='secondary', key='loginbackbtn1', shortcut="control+backspace"):
            st.session_state['login_type'] = None
            st.rerun()

    st.header('Login using password', text_alignment='center')
    st.space()
    st.space()


    teacher_username = st.text_input("Enter username", placeholder='ananyaroy')

    teacher_pass = st.text_input("Enter password", type='password', placeholder="Enter password")

    st.divider()

    btnc1, btnc2 = st.columns(2)

    with btnc1:
        #  Login logic:
        if st.button('Login', icon=':material/passkey:', shortcut='control+enter', width='stretch'):
            ok,result = login_teacher(teacher_username,teacher_pass)
            if ok:
                st.session_state["teacher_user"] = result
                st.session_state.teacher_login_type="logged in"
                st.toast("Welcome",icon="🫣")
                st.success(f"Welcome ,{result['name']}!")
                st.rerun()
            else:
                st.error(result)
            

       

            
           

    with btnc2:
        if st.button('Register Instead', type="primary", icon=':material/passkey:', width='stretch'):
            st.session_state.teacher_login_type = "register"
            st.rerun()

    footer_dashboard()


def teacher_screen_register():
        style_background_dashboard()
        c1, c2 = st.columns(2, vertical_alignment='center', gap='xxlarge')
        with c1:
            header_dashboard()
        with c2:
            if st.button("Go back to Home", type='secondary', key='loginbackbtn2', shortcut="control+backspace"):
                st.session_state['login_type'] = None
                st.rerun()
    
    
    
        st.header('Register your teacher profile')
    
        st.space()
        st.space()
    
        
        teacher_username = st.text_input("Enter username", placeholder='ananyaroy')
    
        teacher_name = st.text_input("Enter name", placeholder='Ananya Roy')
    
        teacher_pass = st.text_input("Enter password", type='password', placeholder="Enter password")
    
        teacher_pass_confirm = st.text_input("Confirm your password", type='password', placeholder="Enter password")
    
        st.divider()
    
        btnc1, btnc2 = st.columns(2)
    
        with btnc1:
            if st.button('Register now', type="primary", icon=':material/passkey:', shortcut='control+enter', width='stretch'):
               ok , message = register_teacher(
                   teacher_username,
                   teacher_name,
                   teacher_pass,
                   teacher_pass_confirm,
               )
               if ok:
                   st.success(message)
                   st.session_state.teacher_login_type="login"
                   st.rerun()
               else:
                   st.error(message)
                
    
        with btnc2:
            if st.button('Login Instead', type="secondary", icon=':material/passkey:', width='stretch'):
                st.session_state.teacher_login_type = "login"
                st.rerun()
    
        footer_dashboard()