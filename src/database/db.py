from pydantic import ValidationError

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


# insert teacher or student row (used in create_teacher, create_student)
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


# get student by username (used in auth/login.py)
def get_student_by_username(username: str) -> dict | None:
    return check_existence("students", username)


# save 128d face vector for student (used in face registration)
def save_student_embedding(username, embedding):
    supabase.table("students").update({
        "face_embedding": embedding.tolist()
    }).eq("username", username).execute()


# find top-2 matching students for faceid login
def find_student_by_face(embedding):
    res = supabase.rpc("match_student_face", {
        "query_embedding": embedding.tolist()
    }).execute()
    return res.data or []


# batch match faces by class, section, subject (used in face_pipeline.py)
def find_class_students(embeddings, student_class, section, subject_id):
    vectors = [e.tolist() for e in embeddings]
    res = supabase.rpc("match_class_faces", {
        "query_embeddings": vectors,
        "target_class": student_class,
        "target_section": section,
        "target_subject_id": subject_id,
    }).execute()
    return res.data or []


# bulk insert attendance rows in 1 call
def save_attendance_bulk(records):
    if not records:
        return []
    res = supabase.table("attendance").insert(records).execute()
    return res.data or []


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


def get_all_students():
    response = supabase.table('student').select("*").execute()
    return response.data
