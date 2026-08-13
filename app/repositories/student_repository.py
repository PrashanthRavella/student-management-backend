from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.student import Student
from app.schemas.student import StudentCreate, StudentUpdate

SORT_COLUMNS = {
    "student_id": Student.student_id,
    "first_name": Student.first_name,
    "last_name": Student.last_name,
    "email": Student.email,
    "department": Student.department,
    "program": Student.program,
    "enrollment_date": Student.enrollment_date,
    "status": Student.status,
    "created_at": Student.created_at,
}


class StudentRepository:
    def __init__(self, database: Session):
        self.database = database

    def get(self, student_pk: int) -> Student | None:
        return self.database.get(Student, student_pk)

    def find_by_student_id(self, student_id: str) -> Student | None:
        return self.database.scalar(
            select(Student).where(func.lower(Student.student_id) == student_id.lower())
        )

    def find_by_email(self, email: str) -> Student | None:
        return self.database.scalar(
            select(Student).where(func.lower(Student.email) == email.lower())
        )

    def list(
        self,
        *,
        search: str | None,
        department: str | None,
        status: str | None,
        sort_by: str,
        sort_order: str,
        page: int,
        page_size: int,
        allowed_ids: set[int] | None = None,
    ) -> tuple[list[Student], int]:
        statement = select(Student)
        if allowed_ids is not None:
            statement = statement.where(Student.id.in_(allowed_ids))
        if search:
            term = f"%{search.strip().lower()}%"
            statement = statement.where(
                or_(
                    func.lower(Student.first_name).like(term),
                    func.lower(Student.last_name).like(term),
                    func.lower(Student.student_id).like(term),
                    func.lower(Student.email).like(term),
                )
            )
        if department:
            statement = statement.where(
                func.lower(Student.department) == department.strip().lower()
            )
        if status:
            statement = statement.where(func.lower(Student.status) == status.lower())

        total = (
            self.database.scalar(
                select(func.count()).select_from(statement.order_by(None).subquery())
            )
            or 0
        )
        column = SORT_COLUMNS[sort_by]
        ordering = column.desc() if sort_order == "desc" else column.asc()
        statement = statement.order_by(ordering, Student.id.asc())
        statement = statement.offset((page - 1) * page_size).limit(page_size)
        return list(self.database.scalars(statement).all()), total

    def add(self, data: StudentCreate) -> Student:
        student = Student(**data.model_dump())
        self.database.add(student)
        self.database.flush()
        return student

    def update(self, student: Student, data: StudentUpdate) -> Student:
        for field, value in data.model_dump().items():
            setattr(student, field, value)
        student.updated_at = datetime.now(timezone.utc)
        self.database.flush()
        return student

    def delete(self, student: Student) -> None:
        self.database.delete(student)
        self.database.flush()

    def dashboard_summary(self, allowed_ids: set[int] | None = None) -> dict[str, object]:
        scope = [] if allowed_ids is None else [Student.id.in_(allowed_ids)]
        status_counts = dict(
            self.database.execute(
                select(Student.status, func.count(Student.id))
                .where(*scope)
                .group_by(Student.status)
            ).all()
        )
        department_rows = self.database.execute(
            select(Student.department, func.count(Student.id))
            .where(*scope)
            .group_by(Student.department)
            .order_by(func.count(Student.id).desc(), Student.department.asc())
        ).all()
        now = datetime.now(timezone.utc)
        month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        new_this_month = (
            self.database.scalar(
                select(func.count(Student.id)).where(Student.created_at >= month_start, *scope)
            )
            or 0
        )
        total = sum(status_counts.values())
        return {
            "total_students": total,
            "active_students": status_counts.get("Active", 0),
            "inactive_students": status_counts.get("Inactive", 0),
            "graduated_students": status_counts.get("Graduated", 0),
            "suspended_students": status_counts.get("Suspended", 0),
            "new_students_this_month": new_this_month,
            "students_by_department": [
                {"department": department, "count": count} for department, count in department_rows
            ],
        }
