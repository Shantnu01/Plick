import bcrypt
from pydantic import ValidationError

from src.database.db import (
    check_existence,
    create_student,
    create_teacher,
    get_student_by_username,
    get_teacher_by_username,
)
from src.errors.handlers import format_validation_error
from src.schemas import LoginInput, StudentRegisterInput, TeacherRegisterInput


def hash_pass(pwd: str) -> str:
    return bcrypt.hashpw(pwd.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_pass(pwd: str, hashed: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(pwd.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def _register_user(
    role: str,
    data: TeacherRegisterInput | StudentRegisterInput,
) -> tuple[bool, str]:
    """Create a teacher or student account from a validated Pydantic model."""
    table_name = "teachers" if role == "teacher" else "students"
    if check_existence(table_name, data.username):
        return False, "Username already exists."

    if role == "teacher":
        ok, result = create_teacher(data.username, data.password, data.name)
    else:
        roll_no = data.roll_no if isinstance(data, StudentRegisterInput) else None
        ok, result = create_student(data.username, data.password, data.name, roll_no=roll_no)

    if not ok:
        return False, str(result)
    return True, f"{role.capitalize()} account registered successfully!"


def _login_user(role: str, data: LoginInput) -> tuple[bool, dict | str]:
    """Authenticate a teacher or student from a validated `LoginInput` model."""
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

    safe_user = {k: v for k, v in user.items() if k != "password"}
    return True, safe_user


def register_teacher(
    username: str,
    name: str,
    password: str,
    confirm_password: str,
) -> tuple[bool, str]:
    """Validate incoming data with Pydantic and register a new teacher."""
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


def login_teacher(username: str, password: str) -> tuple[bool, dict | str]:
    """Validate incoming data with Pydantic and authenticate a teacher."""
    try:
        data = LoginInput(username=username, password=password)
    except ValidationError as e:
        return False, format_validation_error(e)

    return _login_user("teacher", data)


def register_student(
    username: str,
    name: str,
    password: str,
    confirm_password: str,
    roll_no: str | None = None,
) -> tuple[bool, str]:
    """Validate incoming data with Pydantic and register a new student."""
    try:
        data = StudentRegisterInput(
            username=username,
            name=name,
            password=password,
            confirm_password=confirm_password,
            roll_no=roll_no,
        )
    except ValidationError as e:
        return False, format_validation_error(e)

    return _register_user("student", data)


def login_student(username: str, password: str) -> tuple[bool, dict | str]:
    """Validate incoming data with Pydantic and authenticate a student."""
    try:
        data = LoginInput(username=username, password=password)
    except ValidationError as e:
        return False, format_validation_error(e)

    return _login_user("student", data)
