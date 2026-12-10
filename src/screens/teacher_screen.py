import streamlit as st
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
from src.components.header import header_dashboard
from src.ui.base_layout import style_background_dashboard,style_base_layout
import io
import time as pytime
from src.components.footer import footer_dashboard
from src.auth.login import login_teacher, register_teacher
from src.components.subject_card import subject_card
from src.components.dialog_add_photo import add_photos_dialog
from src.components.dialog_create_subject import create_subject_dialog
from src.components.dialog_share_subject import share_subject_dialog
from src.components.dialog_voice_attendance import voice_attendance_dialog
from src.database.teacher_db import (
    add_subject_slot,
    delete_subject,
    delete_subject_slot,
    get_attendance_for_subject,
    get_attendance_records,
    get_enrolled_students,
    get_subject_stats,
    get_teacher_slots_by_day,
    get_teacher_subjects,
    save_attendance_bulk,
    update_subject,
    update_subject_slot,
)
from utils.queue import enqueue_job,get_job_status
from worker_tasks import run_face_scan_job,run_voice_scan_job

from src.pipelines.face_pipeline import predict_attendance
from utils.rate_limit import allow_request
import pandas as pd 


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
    teacher_id=st.session_state.teacher_data["teacher_id"]
    st.header("Attendance Records")

    rows = get_attendance_records(teacher_id)
    if not rows:
        st.info("No attendance records found yet.")
        return

    data = []
    for r in rows:
        sub = r.get("subjects") or {}
        data.append({
            "Date": r["attendance_date"],
            "Subject": sub.get("name", "-"),
            "Code": sub.get("code", "-"),
            "ClassNum": sub.get("class"),
            "Section": sub.get("section"),
            "Class": f"{sub.get('class', '-')}-{sub.get('section', '-')}",
            "is_present": bool(r.get("is_present", False)),
        })

    df = pd.DataFrame(data)

    # filter by date, class, and section
    c1, c2, c3 = st.columns(3)
    with c1:
        selected_date = st.date_input("Date", value=None)
    with c2:
        classes = ["All"] + sorted(df["ClassNum"].dropna().unique().tolist())
        selected_class = st.selectbox("Class", classes)
    with c3:
        sections = ["All"] + sorted(df["Section"].dropna().unique().tolist())
        selected_section = st.selectbox("Section", sections)

    if selected_date is not None:
        df = df[df["Date"] == str(selected_date)]
    if selected_class != "All":
        df = df[df["ClassNum"] == selected_class]
    if selected_section != "All":
        df = df[df["Section"] == selected_section]

    if df.empty:
        st.info("No attendance records match these filters.")
        return

    summary = (
        df.groupby(["Date", "Subject", "Code", "Class"])
        .agg(Present=("is_present", "sum"), Total=("is_present", "count"))
        .reset_index()
        .sort_values(by="Date", ascending=False)
    )
    summary["Stats"] = "✅ " + summary["Present"].astype(str) + " / " + summary["Total"].astype(str)

    st.dataframe(summary[["Date", "Subject", "Code", "Class", "Stats"]], width="stretch", hide_index=True)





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
                st.toast(f"Welcome, {result['name']}!", icon="🫣")
                st.success(f"Welcome, {result['name']}!")
                import time as _time
                _time.sleep(1)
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


CLASS_HOURS = [
    "06:00 AM - 07:00 AM",
    "07:00 AM - 08:00 AM",
    "08:00 AM - 09:00 AM",
    "09:00 AM - 10:00 AM",
    "10:00 AM - 11:00 AM",
    "11:00 AM - 12:00 PM",
    "12:00 PM - 01:00 PM",
    "01:00 PM - 02:00 PM",
    "02:00 PM - 03:00 PM",
]


def teacher_tab_manage_subjects():
    data = st.session_state.teacher_data
    teacher_id = data["teacher_id"]

    c1, c2 = st.columns(2, vertical_alignment="center")
    with c1:
        st.header("Manage Subjects")
    with c2:
        if st.button("Create New Subject", type="primary", icon=":material/add:", width="stretch"):
            create_subject_dialog(teacher_id)

    subjects = get_teacher_subjects(teacher_id)
    if subjects:
        st.divider()
        st.subheader("Add Class Timing (Day Order & Time)")
        c1, c2, c3 = st.columns(3)
        with c1:
            picked = st.selectbox(
                "Subject",
                subjects,
                format_func=lambda s: f"{s['name']} ({s['class']}-{s['section']})",
                key="add_slot_subject",
            )
        with c2:
            day_order = st.selectbox("Day Order", [1, 2, 3, 4, 5, 6], key="add_slot_day")

        # show only empty 1-hour slots (6 AM - 3 PM) for the selected day order
        taken_slots = {
            sl["time_slot"]
            for s in subjects
            for sl in (s.get("subject_slots") or [])
            if int(sl["day_order"]) == int(day_order)
        }
        empty_slots = [h for h in CLASS_HOURS if h not in taken_slots]

        with c3:
            if empty_slots:
                time_slot = st.selectbox("Empty Time Slot", empty_slots, key="add_slot_time")
            else:
                st.warning("All 6 AM - 3 PM slots are booked.")
                time_slot = None

        if st.button("Add Slot", type="secondary", disabled=not empty_slots):
            ok, res = add_subject_slot(picked["subject_id"], day_order, time_slot, teacher_id=teacher_id)
            if ok:
                st.success("Slot Added")
                st.rerun()
            else:
                st.error(res)

    st.divider()
    st.subheader("Your Subjects")
    if not subjects:
        st.info("No subjects created yet.")
        return

    for sub in subjects:
        slots = sub.get("subject_slots") or []
        slot_text = ", ".join(f"Day {sl['day_order']} ({sl['time_slot']})" for sl in slots) or "No slots yet"
        total_students, total_classes = get_subject_stats(sub["subject_id"], sub["class"], sub["section"])
        stats = [
            ("🫂", "Students", total_students),
            ("🕰️", "Classes", total_classes),
            ("📅", "Schedule", slot_text),
        ]

        def share_btn(s=sub, s_slots=slots):
            if st.button(f"Share Code: {s['code']}", key=f"share_{s['subject_id']}", icon=":material/share:", type="secondary", width="stretch"):
                share_subject_dialog(s["name"], s["code"])
            with st.expander("Edit / Delete Subject"):
                new_name = st.text_input("Subject Name", value=s["name"], key=f"sub_name_{s['subject_id']}")
                sc1, sc2 = st.columns(2)
                with sc1:
                    new_class = st.number_input("Class", min_value=1, max_value=12, step=1, value=int(s["class"]), key=f"sub_cls_{s['subject_id']}")
                with sc2:
                    new_sec = st.text_input("Section", value=s["section"], key=f"sub_sec_{s['subject_id']}")
                bc1, bc2 = st.columns(2)
                with bc1:
                    if st.button("Save Subject", key=f"upd_sub_{s['subject_id']}", type="primary", width="stretch"):
                        if not new_name.strip() or not new_sec.strip():
                            st.error("Name and section are required.")
                        else:
                            ok, res = update_subject(s["subject_id"], teacher_id, new_name, new_class, new_sec)
                            if ok:
                                st.success("Subject updated!")
                                st.rerun()
                            else:
                                st.error(res)
                with bc2:
                    if st.button("Delete Subject", key=f"del_sub_{s['subject_id']}", icon=":material/delete:", type="tertiary", width="stretch"):
                        ok, res = delete_subject(s["subject_id"], teacher_id)
                        if ok:
                            st.rerun()
                        else:
                            st.error(res)
            if s_slots:
                with st.expander("Edit / Delete Timings"):
                    for sl in s_slots:
                        c1, c2, c3, c4 = st.columns([2, 2, 1, 1], vertical_alignment="bottom")
                        with c1:
                            new_day = st.selectbox("Day", [1, 2, 3, 4, 5, 6], index=int(sl["day_order"]) - 1, key=f"day_{sl['slot_id']}")
                        with c2:
                            slot_options = CLASS_HOURS if sl["time_slot"] in CLASS_HOURS else [sl["time_slot"]] + CLASS_HOURS
                            new_time = st.selectbox(
                                "Time",
                                slot_options,
                                index=slot_options.index(sl["time_slot"]),
                                key=f"time_{sl['slot_id']}",
                            )
                        with c3:
                            if st.button("Save", key=f"upd_slot_{sl['slot_id']}", type="primary", width="stretch"):
                                ok, res = update_subject_slot(sl["slot_id"], new_day, new_time, teacher_id=teacher_id)
                                if ok:
                                    st.success("Updated!")
                                    st.rerun()
                                else:
                                    st.error(res)
                        with c4:
                            if st.button("Del", key=f"del_slot_{sl['slot_id']}", type="tertiary", width="stretch"):
                                ok, res = delete_subject_slot(sl["slot_id"])
                                if ok:
                                    st.rerun()
                                else:
                                    st.error(res)

        subject_card(
            name=sub["name"],
            code=sub["code"],
            section=sub["section"],
            stats=stats,
            footer_callback=share_btn,
        )


def now_ist():
    return datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)


def can_edit_attendance(att_date):
    start = datetime.combine(att_date, time(5, 0))
    end = datetime.combine(att_date + timedelta(days=1), time(4, 0))
    return start <= now_ist() <= end

def teacher_tab_take_attendance():
    data=st.session_state.teacher_data
    teacher_id=data["teacher_id"]

    st.header("Take Attendance !")

    c1,c2 = st.columns(2)

    with c1:
        att_date = now_ist().date()
        st.write(f"**Date:** {att_date}")
    with c2:
        day_order=st.selectbox("Day Order",[1,2,3,4,5,6])

    slots = get_teacher_slots_by_day(teacher_id, day_order)

    if not slots:
        st.info("No classes scheduled for this Day Order.")
        return

    for slot in slots:
        sub = slot["subjects"]
        label = f"{sub['name']} | Class {sub['class']}-{sub['section']} | {slot['time_slot']}"
        if st.button(label, key=f"pick_{slot['slot_id']}", width="stretch"):
            st.session_state["slot_selected"] = slot
            saved = get_attendance_for_subject(sub["subject_id"], att_date, hour=slot["slot_id"])
            st.session_state["present_set"] = {sid for sid, ok in saved.items() if ok}
            st.rerun()

    slot = st.session_state.get("slot_selected")
    if not slot:
        return
    sub = slot["subjects"]
    st.divider()
    st.subheader(f"{sub['name']} - Class {sub['class']}-{sub['section']} ({slot['time_slot']})")

    editable = can_edit_attendance(att_date)

    if not editable:
        st.warning("Attendance locked!")

    roster = get_enrolled_students(sub["class"],sub["section"],sub["subject_id"])
    if not roster:
        st.info("No students enrolled in this class/section/subject.")
        return
    present_set = st.session_state.setdefault("present_set", set())
    st.session_state.setdefault("attendance_images", [])
    editor_key = f"editor_{slot['slot_id']}_{att_date}"

    # sync any manual table edits into present_set before running a new AI scan
    def sync_manual_edits():
        edits = (st.session_state.get(editor_key) or {}).get("edited_rows", {})
        for idx, changes in edits.items():
            if "Present" in changes and int(idx) < len(roster):
                sid = roster[int(idx)]["student_id"]
                if changes["Present"]:
                    present_set.add(sid)
                else:
                    present_set.discard(sid)

    # 4-column photo gallery preview
    if st.session_state["attendance_images"]:
        st.subheader("Added Photos")
        gallery = st.columns(4)
        for idx, img in enumerate(st.session_state["attendance_images"]):
            with gallery[idx % 4]:
                st.image(img, caption=f"Photo {idx + 1}", width="stretch")

    has_photos = bool(st.session_state["attendance_images"])
    b1, b2, b3, b4 = st.columns(4)
    with b1:
        if st.button("Add Photos", type="primary", icon=":material/photo_prints:", disabled=not editable, width="stretch"):
            add_photos_dialog()
    with b2:
        if st.button("Clear Photos", type="tertiary", icon=":material/delete:", disabled=not editable or not has_photos, width="stretch"):
            st.session_state["attendance_images"] = []
            st.rerun()
    with b3:
        if st.button("Scan Faces", type="secondary", icon=":material/analytics:", disabled=not editable or not has_photos, width="stretch"):
            if not allow_request(f"scan:{teacher_id}", limit=10, window_sec=60):
                st.error("Too many scan requests. Please wait 1 minute.")
            else:
                with st.spinner("Scanning faces..."):
                    sync_manual_edits()
                    photo_bytes = []
                    for img in st.session_state["attendance_images"]:
                        buf = io.BytesIO()
                        img.save(buf, format="JPEG")
                        photo_bytes.append(buf.getvalue())

                    job=  enqueue_job(run_face_scan_job,
                                     photo_bytes
                                     ,sub["class"], 
                                     sub["section"],
                                     sub["subject_id"])
                    if job:
                        st.session_state["active_face_job"] = job
                        st.rerun()
                    else:
                        images = [np.array(img) for img in st.session_state["attendance_images"]]
                        found_ids = predict_attendance(images, sub["class"], sub["section"], sub["subject_id"])
                    
                        present_set.update(found_ids)
                        st.session_state.pop(editor_key, None)
                        st.session_state["scan_remark"] = f"Matched {len(found_ids)} student(s) by face."
                        st.rerun()
    with b4:
        if st.button("Voice Scan", type="primary", icon=":material/mic:", disabled=not editable, width="stretch"):
            sync_manual_edits()
            voice_attendance_dialog(sub, slot, att_date, editor_key)


    
    for job_key, label in [("active_face_job", "face"), ("active_voice_job", "voice")]:
        job_id = st.session_state.get(job_key)
        if not job_id:
            continue
        polls_key = f"{job_key}_polls"
        status, found_ids = get_job_status(job_id)
        if status == "running":
            polls = st.session_state.get(polls_key, 0) + 1
            if polls > 5:
                st.session_state.pop(job_key, None)
                st.session_state.pop(polls_key, None)
                st.error(f"{label.capitalize()} scan timed out. Please try again.")
            else:
                st.session_state[polls_key] = polls
                with st.spinner(f"Scanning {label} in background... ({polls}/5)"):
                    pytime.sleep(2)
                    st.rerun()
        elif status == "done":
            st.session_state.pop(job_key, None)
            st.session_state.pop(polls_key, None)
            present_set.update(found_ids or [])
            st.session_state.pop(editor_key, None)
            st.session_state["scan_remark"] = f"Matched {len(found_ids or [])} student(s) by {label}."
            st.rerun()
        else:
            st.session_state.pop(job_key, None)
            st.session_state.pop(polls_key, None)
            st.error(f"{label.capitalize()} scan failed. Check your worker terminal.")
     
 

    if st.session_state.get("scan_remark"):
        st.success(st.session_state.pop("scan_remark"))

    #Manual Override + Save
    st.subheader("Student List (Manual)")
    table_rows = [
        {
            "student_id": s["student_id"],
            "Name": s["name"],
            "Username": s["username"],
            "Present": s["student_id"] in present_set,
        }
        for s in roster
    ]

    edited_df = st.data_editor(
        pd.DataFrame(table_rows),
        disabled=["student_id", "Name", "Username"] if editable else True,
        column_config={"student_id": None},  # hide internal ID column
        hide_index=True,
        width="stretch",
        key=editor_key,
    )

    if st.button("Save Attendance", type="primary", disabled=not editable, width="stretch"):
        records = [
            {
                "student_id": int(row["student_id"]),
                "subject_id": sub["subject_id"],
                "teacher_id": teacher_id,
                "attendance_date": str(att_date),
                "hour": slot["slot_id"],
                "is_present": bool(row["Present"]),
            }
            for _, row in edited_df.iterrows()
        ]
        ok, res = save_attendance_bulk(records)
        if ok:
            st.success("Attendance saved!")
        else:
            st.error(res)
   


