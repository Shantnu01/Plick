from pydantic import ValidationError


# clean pydantic error for ui (used in auth/login.py, database/db.py)
def format_validation_error(err: ValidationError) -> str:
    first = err.errors()[0]
    field = ".".join(str(x) for x in first.get("loc", []))
    msg = first.get("msg", "Invalid input.").removeprefix("Value error, ")
    return f"{field}: {msg}" if field else msg


# format db errors (used in database/db.py)
def handle_db_error(err: Exception, context: str = "Database") -> str:
    return f"{context} error: {err}"
