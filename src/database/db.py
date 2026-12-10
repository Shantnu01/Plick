from pydantic import ValidationError
import streamlit as st

from src.database.config import supabase
from src.errors.handlers import format_validation_error, handle_db_error
from src.schemas import UserDBCreate


# check if username exists (used in auth/login.py, db.py)
def check_existence(table_name: str, username: str) -> dict | None:
    try:
        response = (
            supabase.table(table_name)
            .select("*")
            .eq("username", username)
            .maybe_single()
            .execute()
        )
        return response.data if response and response.data else None
    except Exception as e:
        print(handle_db_error(e, f"Database lookup ({table_name})"))
        return None


# insert teacher or student row (used in teacher_db.py, db.py)
def _create_user(record: UserDBCreate) -> tuple[bool, dict | str]:
    if check_existence(record.table_name, record.username):
        return False, "Username already exists."

    payload = record.to_row()
    try:
        response = supabase.table(record.table_name).insert(payload).execute()
        created = response.data[0] if response and response.data else payload
        return True, created
    except Exception as e:
        return False, handle_db_error(e)


# get student by username (used in auth/login.py)
def get_student_by_username(username: str) -> dict | None:
    return check_existence("students", username)


# save 512d face vector for student (used in face registration)
def save_student_embedding(username, embedding):
    vec = embedding.tolist() if hasattr(embedding, "tolist") else list(embedding)
    supabase.table("students").update({
        "face_embedding": vec
    }).eq("username", username).execute()


# save 256d voice vector for student (used in voice registration)
def save_student_voice_embedding(username, embedding):
    supabase.table("students").update({
        "voice_embedding": embedding
    }).eq("username", username).execute()


# find top-2 matching students for faceid login
def find_student_by_face(embedding):
    try:
        res = supabase.rpc("match_student_face", {
            "query_embedding": embedding.tolist()
        }).execute()
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "FaceID login"))
        return []


# batch match faces by class, section, subject (used in face_pipeline.py)
def find_class_students(embeddings, student_class, section, subject_id):
    try:
        # PostgREST needs each vector inside vector[] formatted as "[v1,v2,...]"
        vectors = [f"[{','.join(map(str, e.tolist()))}]" for e in embeddings]
        res = supabase.rpc("match_class_faces", {
            "query_embeddings": vectors,
            "target_class": student_class,
            "target_section": section,
            "target_subject_id": subject_id,
        }).execute()
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Face match"))
        return []


# create student in db (used in auth/login.py)
def create_student(
    username: str,
    password: str,
    name: str,
    roll_no: str | None = None,
    student_class: int | None = None,
    section: str | None = None,
    subject_ids: list[int] | None = None,
) -> tuple[bool, dict | str]:
    from src.auth.login import hash_pass  # local import avoids circular import

    try:
        record = UserDBCreate(
            table_name="students",
            username=username,
            password=hash_pass(password),
            name=name,
            roll_no=roll_no,
            student_class=student_class,
            section=section,
            subject_ids=subject_ids or [],
        )
    except ValidationError as e:
        return False, format_validation_error(e)

    return _create_user(record)


def _add_subject_to_student(student_id, subject_id):
    stu_res = (
        supabase.table("students")
        .select("subject_ids")
        .eq("student_id", student_id)
        .maybe_single()
        .execute()
    )
    current_ids = (stu_res.data or {}).get("subject_ids") or []
    if subject_id in current_ids:
        return False, "Already enrolled in this subject."

    updated_ids = current_ids + [subject_id]
    supabase.table("students").update({"subject_ids": updated_ids}).eq("student_id", student_id).execute()
    get_student_subjects.clear()
    return True, updated_ids


# enroll a student into a subject by code, checking class & section (used in dialog_enroll.py, dialog_auto_enroll.py)
def enroll_student_by_code(student_id, student_class, section, code):
    try:
        clean_code = code.strip().upper()
        sub_res = (
            supabase.table("subjects")
            .select("*")
            .eq("code", clean_code)
            .eq("class", student_class)
            .eq("section", section)
            .maybe_single()
            .execute()
        )
        sub = sub_res.data if sub_res else None
        if not sub:
            return False, "No matching subject found for your class and section."

        return _add_subject_to_student(student_id, sub["subject_id"])
    except Exception as e:
        return False, handle_db_error(e, "Enroll subject")


# enroll a student directly by subject_id (used in student_screen.py)
def enroll_student_by_id(student_id, subject_id):
    try:
        return _add_subject_to_student(student_id, subject_id)
    except Exception as e:
        return False, handle_db_error(e, "Enroll subject")


# get all subjects offered for the student's class and section (used in student_screen.py)
@st.cache_data(ttl=30)
def get_available_subjects(student_class, section):
    if student_class is None or not section:
        return []
    try:
        res = (
            supabase.table("subjects")
            .select("*, teachers(name), subject_slots(day_order, time_slot)")
            .eq("class", student_class)
            .eq("section", section)
            .execute()
        )
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Fetch available subjects"))
        return []


# get all subjects a student is enrolled in (used in student_screen.py)
@st.cache_data(ttl=60)
def get_student_subjects(subject_ids):
    if not subject_ids:
        return []
    try:
        res = supabase.table("subjects").select("*").in_("subject_id", subject_ids).execute()
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Fetch student subjects"))
        return []


# get attendance history for a student (used in student_screen.py)
@st.cache_data(ttl=60)
def get_student_attendance(student_id):
    try:
        res = (
            supabase.table("attendance")
            .select("attendance_date, is_present, subject_id, subjects(name, code, class, section)")
            .eq("student_id", student_id)
            .order("attendance_date", desc=True)
            .limit(1000)
            .execute()
        )
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Fetch student attendance"))
        return []
