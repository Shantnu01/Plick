from pydantic import ValidationError

from src.database.config import supabase
from src.errors.handlers import format_validation_error, handle_db_error
from src.schemas import UserDBCreate

def check_existence(table_name: str, username: str) -> dict | None:
    """Return the user row from `table_name` matching `username`, or None."""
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


# add user in the list 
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


def get_teacher_by_username(username: str) -> dict | None:
    """Fetch a teacher record by username."""
    return check_existence("teachers", username)


def create_teacher(username: str, password: str, name: str) -> tuple[bool, dict | str]:
    """Validate and create a new teacher record in the `teachers` table."""
    from src.auth.login import hash_pass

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


def get_student_by_username(username: str) -> dict | None:
    """Fetch a student record by username."""
    return check_existence("students", username)


def create_student(
    username: str,
    password: str,
    name: str,
    roll_no: str | None = None,
) -> tuple[bool, dict | str]:
    from src.auth.login import hash_pass

    try:
        record = UserDBCreate(
            table_name="students",
            username=username,
            password=hash_pass(password),
            name=name,
            roll_no=roll_no,
        )
    except ValidationError as e:
        return False, format_validation_error(e)

    return _create_user(record)
