from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

UserRole = Literal["Admin", "Teacher", "Student", "Parent"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    role: UserRole
    is_active: bool
    student_id: int | None
    last_login_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=256)
    role: UserRole
    student_id: int | None = None
    assigned_student_ids: list[int] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_links(self) -> "UserCreate":
        if self.role == "Student" and self.student_id is None:
            raise ValueError("Student accounts must be linked to a student record")
        if self.role != "Student" and self.student_id is not None:
            raise ValueError("Only Student accounts use student_id")
        if self.role not in {"Teacher", "Parent"} and self.assigned_student_ids:
            raise ValueError("Only Teacher and Parent accounts can have assigned students")
        return self


class UserStatusUpdate(BaseModel):
    is_active: bool


class AuthResponse(BaseModel):
    user: UserResponse
