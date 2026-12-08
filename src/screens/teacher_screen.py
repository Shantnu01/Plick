import streamlit as st
from datetime import datetime, time, timedelta
from src.components.header import header_dashboard
from src.ui.base_layout import style_background_dashboard,style_base_layout
from src.components.footer import footer_dashboard
from src.auth.login import login_teacher, register_teacher
from src.database.teacher_db import get_teacher_subjects,create_subject,get_enrolled_students,save_attendance_bulk,get_attendance_for_subject

from src.pipelines.face_pipeline import predict_attendance
from src.pipelines.voice_pipeline import process_bulk_audio

import numpy as np
from PIL import Image

def teacher_screen():
    style_background_dashboard()
    style_base_layout()
    if st.session_state.get("teacher_data") and st.session_state.get("teacher_login_type") == "logged in":
        teacher_dashboard()
    elif "teacher_login_type" not in st.session_state or st.session_state.teacher_login_type == "login":
        teacher_screen_login()
    elif st.session_state.teacher_login_type == "register":
        teacher_screen_register()


    

def teacher_dashboard():
    teacher_data=st.session_state.teacher_data
    c1,c2 = st.columns(2,vertical_alignment='center',gap ='xxlarge')
    with c1:
        header_dashboard()
    with c2:
        st.subheader(f"Welcome , {teacher_data['name']}")
        if st.button("Logout",type="secondary",key ="loginbackbtn",shortcut="control+backspace"):
            st.session_state["is_logged_in"] = False
            del st.session_state.teacher_data
            st.session_state.teacher_login_type = "login"
            st.rerun()

    st.space()

    if "current_teacher_tab" not in st.session_state:
        st.session_state.current_teacher_tab = 'take_attendance'
    tab1, tab2, tab3 = st.columns(3)


    with tab1:
        type1 = "primary" if st.session_state.current_teacher_tab == 'take_attendance' else "tertiary"
        if st.button('Take Attendance',type=type1, width='stretch', icon=':material/ar_on_you:'):
            st.session_state.current_teacher_tab = 'take_attendance'
            st.rerun()

    with tab2:
        type2 = "primary" if st.session_state.current_teacher_tab == 'manage_subjects' else "tertiary"
        if st.button('Manage Subjects', type=type2, width='stretch', icon=':material/book_ribbon:'):
            st.session_state.current_teacher_tab = 'manage_subjects'
            st.rerun()

    with tab3:
        type3 = "primary" if st.session_state.current_teacher_tab == 'attendance_records' else "tertiary"
        if st.button('Attendance Records',type=type3, width='stretch', icon=':material/cards_stack:'):
            st.session_state.current_teacher_tab = 'attendance_records'
            st.rerun()
    st.divider()

    if st.session_state.current_teacher_tab == "take_attendance":
        teacher_tab_take_attendance()
    if st.session_state.current_teacher_tab == "manage_subjects":
        teacher_tab_manage_subjects()
    if st.session_state.current_teacher_tab == "attendance_records":
        teacher_tab_attendance_records()




def teacher_tab_attendance_records():
    st.info("Attendance Records coming soon.")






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
                st.session_state["teacher_data"] = result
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


def teacher_tab_manage_subjects():
    data=st.session_state.teacher_data
    teacher_id=data["teacher_id"]

    st.header("Manage Subjects")

    with st.form("create_subject_form"):
        c1,c2 =st.columns(2)

        with c1:
            name=st.text_input("Subject Name",placeholder="Mathematics")
            student_class=st.number_input("Class",placeholder="1",max_value=12,min_value=1,step=1)
            day_order=st.selectbox("Day Order",[1,2,3,4,5,6])
        with  c2:
            subject_code =st.text_input("Subject Code",placeholder="CS101")
            section = st.text_input("Section",placeholder="A")
            time_slot=st.time_input("Time Slot")

        if st.form_submit_button("Create Subject",type="primary"):
            if not name.strip() or not subject_code.strip() or not section.strip() or not time_slot:
                st.error("All fields are required.")
            else:
                formatted_time = time_slot.strftime("%I:%M %p")
                ok, res = create_subject(teacher_id, name, subject_code, int(student_class), section, day_order, formatted_time)
                if ok:
                    st.success("Subject Created")
                    st.rerun()
                else:
                    st.error(res)
    st.divider()
    st.subheader("Your Subjects")
    subjects=get_teacher_subjects(teacher_id)
    if not subjects:
        st.info("No subjects created yet.")
        return 
    for sub in subjects:
        st.write(f"**{sub['name']} ({sub['subject_code']})** — Class {sub['class']}-{sub['section']} | Day Order {sub['day_order']} | {sub['time_slot']}")


def can_edit_attendance(att_date):
    start = datetime.combine(att_date, time(5, 0))
    end = datetime.combine(att_date + timedelta(days=1), time(4, 0))
    return start <= datetime.now() <= end

def teacher_tab_take_attendance():
    data=st.session_state.teacher_data
    teacher_id=data["teacher_id"]

    st.header("Take Attendance !")

    c1,c2 = st.columns(2)

    with c1:
        att_date = datetime.now().date()
        st.write(f"**Date:** {att_date}")
    with c2:
        day_order=st.selectbox("Day Order",[1,2,3,4,5,6])

    subjects =get_teacher_subjects(teacher_id,day_order)

    if not subjects:
        st.info("No subject created yet!")
        return
    for sub in subjects:
        label = f"{sub['name']} | Class {sub['class']}-{sub['section']} | {sub['time_slot']}"
        if st.button(label, key=f"pick_{sub['subject_id']}", width="stretch"):
            st.session_state["subject_selected"]=sub
            saved=get_attendance_for_subject(sub["subject_id"],att_date)
            st.session_state["present_set"]={sid for sid,ok in saved.items() if ok}
            st.rerun()

    sub=st.session_state.get("subject_selected")
    if not sub:
        return
    st.divider()
    st.subheader(f"{sub['name']}-Class {sub['class']}-{sub['section']}({sub['time_slot']})")

    editable = can_edit_attendance(att_date)

    if not editable:
        st.warning("Attendace locked !")

    roster = get_enrolled_students(sub["class"],sub["section"],sub["subject_id"])
    if not roster:
        st.info("No students enrolled in this class/section/subject.")
        return
    present_set = st.session_state.setdefault("present_set", set())

    # Face
    photos=st.file_uploader("Upload class photos",type=["jpg","png","jpeg"],accept_multiple_files=True,disabled=not editable)

    if st.button("Scan Faces",disabled=not editable or not photos):
        images=[np.array(Image.open(p).convert("RGB"))for p in photos]
        found_ids=predict_attendance(images,sub["class"],sub["section"],sub["subject_id"])
        present_set.update(found_ids)
        for sid in found_ids:
            st.session_state[f"att_{sid}_{att_date}_{sub['subject_id']}"] = True
        st.success(f"Matched {len(found_ids)} student(s) by face.")
        st.rerun()

    # Voice
    audio = st.audio_input("Record class voice attendance",disabled=not editable)
    if st.button("Scan Voice",disabled=not editable or not audio):
        candidates = {s["student_id"]:s["voice_embedding"] for s in roster if s.get("voice_embedding") }
        matched=process_bulk_audio(audio.getvalue(),candidates)
        present_set.update(matched.keys())
        for sid in matched.keys():
            st.session_state[f"att_{sid}_{att_date}_{sub['subject_id']}"] = True
        st.success(f"Matched {len(matched)} student(s) by voice.")
        st.rerun()

    #Manual Override + Save
    st.subheader("Student List (Manual)")
    records=[]
    for s in roster:
        sid=s["student_id"]
        checked = st.checkbox(
            f"{s['name']} ({s['username']})",
            value=(sid in present_set),
            disabled=not editable,
            key=f"att_{sid}_{att_date}_{sub['subject_id']}",
        )
        records.append({
            "student_id":sid,
            "subject_id": sub["subject_id"],
            "teacher_id": teacher_id,
            "attendance_date": str(att_date),
            "hour": 1,
            "is_present": checked,
        })

    if st.button("Save Attendance", type="primary", disabled=not editable, width="stretch"):
        ok, res = save_attendance_bulk(record)
        if ok:
            st.success("Attendance saved!")
        else:
            st.error(res)
   


