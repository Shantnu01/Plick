from typing import Literal
from pydantic import BaseModel, Field, model_validator


# login form validation (used in auth/login.py)
class LoginInput(BaseModel):
    model_config = {"str_strip_whitespace": True}

    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)


# teacher signup validation (used in auth/login.py)
class TeacherRegisterInput(BaseModel):
    model_config = {"str_strip_whitespace": True}

    username: str = Field(min_length=3, max_length=50)
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6)
    confirm_password: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_passwords(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


# student signup validation (used in auth/login.py)
class StudentRegisterInput(TeacherRegisterInput):
    roll_no: str | None = Field(default=None, max_length=50)
    student_class: int | None = None
    section: str | None = Field(default=None, max_length=20)
    subject_ids: list[int] = Field(default_factory=list)

    @model_validator(mode="after")
    def clean_optional_fields(self):
        if self.roll_no == "":
            self.roll_no = None
        if self.section == "":
            self.section = None
        return self


# db insert payload validation (used in database/db.py)
class UserDBCreate(BaseModel):
    table_name: Literal["teachers", "students"]
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=100)
    roll_no: str | None = None
    student_class: int | None = None
    section: str | None = None
    subject_ids: list[int] = Field(default_factory=list)

    # map python fields to supabase column names
    def to_row(self):
        row = {
            "username": self.username,
            "password": self.password,
            "name": self.name,
        }
        if self.roll_no is not None:
            row["roll_no"] = self.roll_no
        if self.table_name == "students":
            if self.student_class is not None:
                row["class"] = self.student_class
            if self.section is not None:
                row["section"] = self.section
            row["subject_ids"] = self.subject_ids
        return row
