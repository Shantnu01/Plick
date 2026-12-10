import bcrypt
from pydantic import ValidationError

from utils.rate_limit import  allow_request



from src.database.db import (
    check_existence,
    create_student,
    get_student_by_username,
)
from src.database.teacher_db import (
    create_teacher,
    get_teacher_by_username,
)
from src.errors.handlers import format_validation_error
from src.schemas import LoginInput, StudentRegisterInput, TeacherRegisterInput


# hash password with bcrypt (used in database/db.py)
def hash_pass(pwd: str) -> str:
    return bcrypt.hashpw(pwd.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


# check password against bcrypt hash (used in _login_user)
def verify_pass(pwd: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pwd.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


# shared signup logic (used in register_teacher, register_student)
def _register_user(
    role: str,
    data: TeacherRegisterInput | StudentRegisterInput,
) -> tuple[bool, str]:
    if not allow_request(f"register:{role}:{data.username}", limit=5, window_sec=60):
        return False, "Too many registration attempts. Please wait 1 minute."

    table_name = "teachers" if role == "teacher" else "students"
    if check_existence(table_name, data.username):
        return False, "Username already exists."

    if role == "teacher":
        ok, result = create_teacher(data.username, data.password, data.name)
    else:
        ok, result = create_student(
            data.username,
            data.password,
            data.name,
            roll_no=data.roll_no,
            student_class=data.student_class,
            section=data.section,
            subject_ids=data.subject_ids,
        )

    if not ok:
        return False, str(result)
    return True, f"{role.capitalize()} account registered successfully!"


# shared login logic (used in login_teacher, login_student)
def _login_user(role: str, data: LoginInput) -> tuple[bool, dict | str]:
    if not allow_request(f"login:{role}:{data.username}",limit=5,window_sec=60):
        return False,"Too , many login attempts .Please wait 1  minute."
    user = (
        get_teacher_by_username(data.username)
        if role == "teacher"
        else get_student_by_username(data.username)
    )
    if not user:
        return False, "Invalid username or password."

    stored_hash = user.get("password", "")
    if not stored_hash or not verify_pass(data.password, stored_hash):
        return False, "Invalid username or password."

    # remove password before saving user in session
    safe_user = {k: v for k, v in user.items() if k != "password"}
    return True, safe_user


# teacher signup (used in screens/teacher_screen.py)
def register_teacher(
    username: str,
    name: str,
    password: str,
    confirm_password: str,
) -> tuple[bool, str]:
    try:
        data = TeacherRegisterInput(
            username=username,
            name=name,
            password=password,
            confirm_password=confirm_password,
        )
    except ValidationError as e:
        return False, format_validation_error(e)

    return _register_user("teacher", data)


# teacher login (used in screens/teacher_screen.py)
def login_teacher(username: str, password: str) -> tuple[bool, dict | str]:
    try:
        data = LoginInput(username=username, password=password)
    except ValidationError as e:
        return False, format_validation_error(e)

    return _login_user("teacher", data)


# student signup (used in screens/student_screen.py)
def register_student(
    username: str,
    name: str,
    password: str,
    confirm_password: str,
    roll_no: str | None = None,
    student_class: int | None = None,
    section: str | None = None,
    subject_ids: list[int] | None = None,
) -> tuple[bool, str]:
    try:
        data = StudentRegisterInput(
            username=username,
            name=name,
            password=password,
            confirm_password=confirm_password,
            roll_no=roll_no,
            student_class=student_class,
            section=section,
            subject_ids=subject_ids or [],
        )
    except ValidationError as e:
        return False, format_validation_error(e)

    return _register_user("student", data)


# student login (used in screens/student_screen.py)
def login_student(username: str, password: str) -> tuple[bool, dict | str]:
    try:
        data = LoginInput(username=username, password=password)
    except ValidationError as e:
        return False, format_validation_error(e)

    return _login_user("student", data)
