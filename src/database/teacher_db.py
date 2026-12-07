from pydantic import ValidationError

from src.database.config import supabase
from src.database.db import _create_user, check_existence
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


# create a subject for a teacher (used in screens/teacher_screen.py)
def create_subject(teacher_id, name, subject_code, student_class, section, day_order, time_slot):
    try:
        res = supabase.table("subjects").insert({
            "teacher_id": teacher_id,
            "name": name.strip(),
            "subject_code": subject_code.strip().upper(),
            "class": int(student_class),
            "section": section.strip().upper(),
            "day_order": int(day_order),
            "time_slot": str(time_slot).strip(),
        }).execute()
        return True, res.data or []
    except Exception as e:
        return False, handle_db_error(e, "Create subject")


# get all subjects for a teacher, optionally filtered by day_order (used in screens/teacher_screen.py)
def get_teacher_subjects(teacher_id, day_order=None):
    try:
        q = supabase.table("subjects").select("*").eq("teacher_id", teacher_id)
        if day_order is not None:
            q = q.eq("day_order", int(day_order))
        res = q.execute()
        return res.data or []
    except Exception as e:
        print(handle_db_error(e, "Fetch subjects"))
        return []


# get enrolled students by class, section, and subject (used in screens/teacher_screen.py)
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
        return True, res.data or []
    except Exception as e:
        return False, handle_db_error(e, "Save attendance")


# returns attendance for that subject (used in screens/teacher_screen.py)
def get_attendance_for_subject(subject_id, attendance_date):
    try:
        res = (
            supabase.table("attendance")
            .select("student_id, is_present")
            .eq("subject_id", subject_id)
            .eq("attendance_date", str(attendance_date))
            .execute()
        )
        return {row["student_id"]: row["is_present"] for row in (res.data or [])}
    except Exception as e:
        print(handle_db_error(e, "Fetch attendance"))
        return {}
