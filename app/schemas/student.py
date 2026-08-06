from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

StudentStatus = Literal["Active", "Inactive", "Graduated", "Suspended"]


class StudentData(BaseModel):
    student_id: str = Field(min_length=2, max_length=30, examples=["STU0001"])
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    date_of_birth: date | None = None
    department: str = Field(min_length=1, max_length=100)
    program: str = Field(min_length=1, max_length=150)
    enrollment_date: date
    status: StudentStatus

    @field_validator("student_id", "first_name", "last_name", "department", "program")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be blank")
        return cleaned

    @field_validator("student_id")
    @classmethod
    def normalize_student_id(cls, value: str) -> str:
        return value.upper()

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).lower()

    @field_validator("phone")
    @classmethod
    def normalize_optional_phone(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("date_of_birth")
    @classmethod
    def reject_future_birth_date(cls, value: date | None) -> date | None:
        if value is not None and value > date.today():
            raise ValueError("date of birth cannot be in the future")
        return value


class StudentCreate(StudentData):
    pass


class StudentUpdate(StudentData):
    pass


class StudentResponse(StudentData):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StudentPage(BaseModel):
    items: list[StudentResponse]
    page: int
    page_size: int
    total_items: int
    total_pages: int


class DepartmentCount(BaseModel):
    department: str
    count: int


class DashboardSummary(BaseModel):
    total_students: int
    active_students: int
    inactive_students: int
    graduated_students: int
    suspended_students: int
    new_students_this_month: int
    students_by_department: list[DepartmentCount]
