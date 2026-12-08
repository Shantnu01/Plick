from pydantic import ValidationError


# clean pydantic error for ui (used in auth/login.py, database/db.py)
def format_validation_error(err: ValidationError) -> str:
    first = err.errors()[0]
    field = ".".join(str(x) for x in first.get("loc", []))
    msg = first.get("msg", "Invalid input.").removeprefix("Value error, ")
    return f"{field}: {msg}" if field else msg


# log raw db error on server and return safe message for ui (used in db.py, teacher_db.py)
def handle_db_error(err: Exception, context: str = "Database") -> str:
    print(f"{context} error: {err}")
    if "Attendance locked" in str(err):
        return "Attendance is locked outside the 5:00 AM - 4:00 AM window."
    return f"{context} failed. Please try again."
