from typing import Literal
from pydantic import BaseModel, Field, model_validator


class LoginInput(BaseModel):
    model_config = {"str_strip_whitespace": True}

    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)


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


class StudentRegisterInput(TeacherRegisterInput):
    roll_no: str | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def clean_roll_no(self):
        if self.roll_no == "":
            self.roll_no = None
        return self


class UserDBCreate(BaseModel):
    table_name: Literal["teachers", "students"]
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=100)
    roll_no: str | None = None

    def to_row(self):
        row = {
            "username": self.username,
            "password": self.password,
            "name": self.name,
        }
        if self.roll_no is not None:
            row["roll_no"] = self.roll_no
        return row
