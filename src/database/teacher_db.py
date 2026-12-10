import secrets
import string

from pydantic import ValidationError
import streamlit as st

from src.database.config import supabase
from src.database.db import _create_user, check_existence, get_student_attendance
from src.errors.handlers import format_validation_error, handle_db_error
from src.schemas import UserDBCreate


# get teacher by username (used in auth/login.py)
def get_teacher_by_username(username: str) -> dict | None:
    return check_existence("teachers", username)


# create teacher in db (used in auth/login.py)
def create_teacher(username: str, password: str, name: str) -> tuple[bool, dict | str]:
    from src.auth.login import hash_pass  # local import avoids circular import

    try:
        record = UserDBCreate(
            table_name="teachers",
            username=username,
            password=hash_pass(password),
            name=name,
        )
    except ValidationError as e:
        return False, format_validation_error(e)

    return _create_user(record)


# generate a unique 6-character alphanumeric subject code
def generate_unique_subject_code(length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    for _ in range(20):
        code = "".join(secrets.choice(alphabet) for _ in range(length))
        res = supabase.table("subjects").select("subject_id").eq("code", code).execute()
        if not res.data:
            return code
    raise RuntimeError("Could not generate a unique subject code. Please try again.")


# create a subject for a teacher (used in components/dialog_create_subject.py)
def create_subject(teacher_id, name, student_class, section, code=None):
    try:
        clean_code = code.strip().upper() if code else generate_unique_subject_code()
        existing = supabase.table("subjects").select("subject_id").eq("code", clean_code).execute()
        if existing.data:
            return False, "Subject code already exists."

        res = supabase.table("subjects").insert({
            "teacher_id": teacher_id,
            "name": name.strip(),
            "code": clean_code,
            "class": int(student_class),
            "section": section.strip().upper(),
        }).execute()
        get_teacher_subjects.clear()
        return True, res.data or []
    except Exception as e:
        return False, handle_db_error(e, "Create subject")


# update a subject's name, class, and section (used in screens/teacher_screen.py)
def update_subject(subject_id, teacher_id, name, student_class, section):
    try:
        res = (
            supabase.table("subjects")
            .update({
                "name": name.strip(),
                "class": int(student_class),
                "section": section.strip().upper(),
            })
            .eq("subject_id", subject_id)
            .eq("teacher_id", teacher_id)
            .execute()
        )
        from src.database.db import get_available_subjects, get_student_subjects

        get_teacher_subjects.clear()
        get_teacher_slots_by_day.clear()
        get_subject_stats.clear()
        get_available_subjects.clear()
        get_student_subjects.clear()
        return True, res.data or []
    except Exception as e:
        return False, handle_db_error(e, "Update subject")


# delete a subject and its dependent slots/attendance/enrollments (used in screens/teacher_screen.py)
def delete_subject(subject_id, teacher_id):
    try:
        # clean up dependent rows first so foreign key constraints don't block deletion
        supabase.table("subject_slots").delete().eq("subject_id", subject_id).execute()
        supabase.table("attendance").delete().eq("subject_id", subject_id).execute()
        for optional_table in ("attendance_logs", "subject_students", "timetable"):
            try:
                supabase.table(optional_table).delete().eq("subject_id", subject_id).execute()
            except Exception:
                pass

        # remove subject_id from enrolled students' subject_ids array
        enrolled = (
            supabase.table("students")
            .select("student_id, subject_ids")
            .contains("subject_ids", [subject_id])
            .execute()
        )
        for stu in (enrolled.data or []):
            updated_ids = [sid for sid in (stu.get("subject_ids") or []) if sid != subject_id]
            supabase.table("students").update({"subject_ids": updated_ids}).eq("student_id", stu["student_id"]).execute()

        supabase.table("subjects").delete().eq("subject_id", subject_id).eq("teacher_id", teacher_id).execute()

        from src.database.db import get_available_subjects, get_student_subjects

        get_teacher_subjects.clear()
        get_teacher_slots_by_day.clear()
        get_subject_stats.clear()
        get_attendance_records.clear()
        get_available_subjects.clear()
        get_student_subjects.clear()
        get_student_attendance.clear()
        return True, "Subject deleted."
    except Exception as e:
        return False, handle_db_error(e, "Delete subject")


# check if the teacher already has a slot at the same day_order and time_slot
def _has_slot_conflict(teacher_id, day_order, time_slot, exclude_slot_id=None) -> bool:
    if not teacher_id:
        return False
    res = (
        supabase.table("subject_slots")
        .select("slot_id, subjects!inner(teacher_id)")
        .eq("day_order", int(day_order))
        .eq("time_slot", str(time_slot).strip())
        .eq("subjects.teacher_id", teacher_id)
        .execute()
    )
    rows = res.data or []
    if exclude_slot_id is not None:
        rows = [r for r in rows if r["slot_id"] != exclude_slot_id]
    return len(rows) > 0


# add a day_order + time_slot to an existing subject (used in screens/teacher_screen.py)
def add_subject_slot(subject_id, day_order, time_slot, teacher_id=None):
    try:
        if teacher_id is None:
            sub_res = supabase.table("subjects").select("teacher_id").eq("subject_id", subject_id).limit(1).execute()
            teacher_id = sub_res.data[0]["teacher_id"] if sub_res.data else None

        if _has_slot_conflict(teacher_id, day_order, time_slot):
            return False, "A slot is already booked at this day order and time."

        res = supabase.table("subject_slots").insert({
            "subject_id": subject_id,
            "day_order": int(day_order),
            "time_slot": str(time_slot).strip(),
        }).execute()
        get_teacher_subjects.clear()
        get_teacher_slots_by_day.clear()
        return True, res.data or []
    except Exception as e:
        return False, handle_db_error(e, "Add subject slot")


# update an existing slot's day_order and time_slot (used in screens/teacher_screen.py)
def update_subject_slot(slot_id, day_order, time_slot, teacher_id=None):
    try:
        if teacher_id is None:
            sl_res = (
                supabase.table("subject_slots")
                .select("subjects(teacher_id)")
                .eq("slot_id", slot_id)
                .limit(1)
                .execute()
            )
            teacher_id = sl_res.data[0]["subjects"]["teacher_id"] if sl_res.data else None

        if _has_slot_conflict(teacher_id, day_order, time_slot, exclude_slot_id=slot_id):
            return False, "Another slot is already booked at this day order and time."

        res = (
            supabase.table("subject_slots")
            .update({"day_order": int(day_order), "time_slot": str(time_slot).strip()})
            .eq("slot_id", slot_id)
            .execute()
        )
        get_teacher_subjects.clear()
        get_teacher_slots_by_day.clear()
        return True, res.data or []
    except Exception as e:
        return False, handle_db_error(e, "Update subject slot")


# delete an existing slot (used in screens/teacher_screen.py)
def delete_subject_slot(slot_id):
    try:
        supabase.table("subject_slots").delete().eq("slot_id", slot_id).execute()
        get_teacher_subjects.clear()
        get_teacher_slots_by_day.clear()
        return True, "Slot deleted."
    except Exception as e:
        return False, handle_db_error(e, "Delete subject slot")


# get all subjects for a teacher with their slots (used in screens/teacher_screen.py)
@st.cache_data(ttl=60)
def get_teacher_subjects(teacher_id):
    try:
        res = (
            supabase.table("subjects")
            .select("*, subject_slots(slot_id, day_order, time_slot)")
            .eq("teacher_id", teacher_id)
            .execute()
        )
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Fetch subjects"))
        return []


# get teacher's scheduled slots for a specific day_order (used in screens/teacher_screen.py)
@st.cache_data(ttl=60)
def get_teacher_slots_by_day(teacher_id, day_order):
    try:
        res = (
            supabase.table("subject_slots")
            .select("slot_id, day_order, time_slot, subjects!inner(*)")
            .eq("day_order", int(day_order))
            .eq("subjects.teacher_id", teacher_id)
            .execute()
        )
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Fetch day slots"))
        return []


# get enrolled students by class, section, and subject (used in screens/teacher_screen.py)
@st.cache_data(ttl=60)
def get_enrolled_students(student_class, section, subject_id):
    try:
        res = (
            supabase.table("students")
            .select("student_id, name, username, voice_embedding")
            .eq("class", student_class)
            .eq("section", section)
            .contains("subject_ids", [subject_id])
            .execute()
        )
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Fetch enrolled students"))
        return []


# batch match voice embeddings by class, section, and subject (used in voice_pipeline.py)
def find_class_students_by_voice(embeddings, student_class, section, subject_id):
    try:
        vectors = [f"[{','.join(map(str, e.tolist()))}]" for e in embeddings]
        res = supabase.rpc("match_class_voices", {
            "query_embeddings": vectors,
            "target_class": student_class,
            "target_section": section,
            "target_subject_id": subject_id,
        }).execute()
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Voice match"))
        return []


# bulk save attendance rows in 1 call (used in screens/teacher_screen.py)
def save_attendance_bulk(records):
    if not records:
        return True, []
    try:
        res = (
            supabase.table("attendance")
            .upsert(records, on_conflict="student_id,subject_id,attendance_date,hour")
            .execute()
        )
        get_subject_stats.clear()
        get_attendance_records.clear()
        get_student_attendance.clear()
        return True, res.data or []
    except Exception as e:
        return False, handle_db_error(e, "Save attendance")


# get enrolled student count and total classes held for a subject (used in screens/teacher_screen.py)
@st.cache_data(ttl=60)
def get_subject_stats(subject_id, student_class, section):
    try:
        stu_res = (
            supabase.table("students")
            .select("student_id", count="exact")
            .eq("class", student_class)
            .eq("section", section)
            .contains("subject_ids", [subject_id])
            .execute()
        )
        total_students = stu_res.count or 0

        att_res = (
            supabase.table("attendance")
            .select("attendance_date, hour")
            .eq("subject_id", subject_id)
            .execute()
        )
        sessions = {(r["attendance_date"], r["hour"]) for r in (att_res.data or [])}
        return total_students, len(sessions)
    except Exception as e:
        print(handle_db_error(e, "Fetch subject stats"))
        return 0, 0


# returns attendance for that subject and slot (used in screens/teacher_screen.py)
def get_attendance_for_subject(subject_id, attendance_date, hour=1):
    try:
        res = (
            supabase.table("attendance")
            .select("student_id, is_present")
            .eq("subject_id", subject_id)
            .eq("attendance_date", str(attendance_date))
            .eq("hour", int(hour))
            .execute()
        )
        return {row["student_id"]: row["is_present"] for row in (res.data or [])}
    except Exception as e:
        print(handle_db_error(e, "Fetch attendance"))
        return {}


@st.cache_data(ttl=60)
def get_attendance_records(teacher_id):
    try:
        res = (
            supabase.table("attendance")
            .select("attendance_date, is_present, subjects(name, code, class, section)")
            .eq("teacher_id", teacher_id)
            .order("attendance_date", desc=True)
            .limit(1000)
            .execute()
        )
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Fetch attendance records"))
        return []
    