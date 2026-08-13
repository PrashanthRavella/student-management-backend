from math import ceil

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.student import Student
from app.repositories.student_repository import SORT_COLUMNS, StudentRepository
from app.schemas.student import DashboardSummary, StudentCreate, StudentPage, StudentUpdate


class StudentNotFoundError(Exception):
    pass


class StudentConflictError(Exception):
    pass


class StudentService:
    def __init__(self, database: Session):
        self.database = database
        self.repository = StudentRepository(database)

    def _check_unique(self, student_id: str, email: str, exclude_id: int | None = None) -> None:
        existing_id = self.repository.find_by_student_id(student_id)
        if existing_id and existing_id.id != exclude_id:
            raise StudentConflictError(f"Student ID '{student_id}' already exists")
        existing_email = self.repository.find_by_email(email)
        if existing_email and existing_email.id != exclude_id:
            raise StudentConflictError(f"Email '{email}' already exists")

    def _commit(self) -> None:
        try:
            self.database.commit()
        except IntegrityError as exc:
            self.database.rollback()
            raise StudentConflictError("Student ID or email already exists") from exc

    def create(self, data: StudentCreate) -> Student:
        self._check_unique(data.student_id, str(data.email))
        student = self.repository.add(data)
        self._commit()
        self.database.refresh(student)
        return student

    def get(self, student_pk: int) -> Student:
        student = self.repository.get(student_pk)
        if student is None:
            raise StudentNotFoundError(f"Student {student_pk} was not found")
        return student

    def list(self, **filters: object) -> StudentPage:
        sort_by = str(filters["sort_by"])
        if sort_by not in SORT_COLUMNS:
            sort_by = "student_id"
        sort_order = str(filters["sort_order"]).lower()
        if sort_order not in {"asc", "desc"}:
            sort_order = "asc"
        page = int(filters["page"])
        page_size = int(filters["page_size"])
        items, total = self.repository.list(
            search=filters.get("search") if isinstance(filters.get("search"), str) else None,
            department=(
                filters.get("department") if isinstance(filters.get("department"), str) else None
            ),
            status=filters.get("status") if isinstance(filters.get("status"), str) else None,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
            allowed_ids=(
                filters.get("allowed_ids") if isinstance(filters.get("allowed_ids"), set) else None
            ),
        )
        return StudentPage(
            items=items,
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=ceil(total / page_size) if total else 0,
        )

    def update(self, student_pk: int, data: StudentUpdate) -> Student:
        student = self.get(student_pk)
        self._check_unique(data.student_id, str(data.email), exclude_id=student_pk)
        student = self.repository.update(student, data)
        self._commit()
        self.database.refresh(student)
        return student

    def delete(self, student_pk: int) -> None:
        student = self.get(student_pk)
        self.repository.delete(student)
        self._commit()

    def dashboard(self, allowed_ids: set[int] | None = None) -> DashboardSummary:
        return DashboardSummary.model_validate(self.repository.dashboard_summary(allowed_ids))
