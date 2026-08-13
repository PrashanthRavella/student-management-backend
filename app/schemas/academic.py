from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CourseCreate(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    credits: int = Field(default=3, ge=1, le=12)
    teacher_id: int | None = None


class CourseResponse(CourseCreate):
    id: int
    is_active: bool
    created_at: datetime
    teacher_email: str | None = None
    enrolled_students: int = 0

    model_config = ConfigDict(from_attributes=True)


class EnrollmentCreate(BaseModel):
    student_id: int


class EnrollmentResponse(BaseModel):
    id: int
    course_id: int
    student_id: int
    enrolled_at: datetime
    student_name: str
    student_number: str


class GradeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    score: float = Field(ge=0)
    maximum_score: float = Field(gt=0)
    weight: float | None = Field(default=None, gt=0, le=100)
    feedback: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def score_within_maximum(self) -> "GradeCreate":
        if self.score > self.maximum_score:
            raise ValueError("score cannot exceed maximum_score")
        return self


class GradeResponse(GradeCreate):
    id: int
    enrollment_id: int
    graded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StudentCourseDetail(BaseModel):
    enrollment: EnrollmentResponse
    course: CourseResponse
    grades: list[GradeResponse]
    percentage: float | None
