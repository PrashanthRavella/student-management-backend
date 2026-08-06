from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.dependencies import StudentServiceDependency
from app.schemas.student import StudentCreate, StudentPage, StudentResponse, StudentUpdate
from app.services.student_service import StudentConflictError, StudentNotFoundError

router = APIRouter(prefix="/students", tags=["students"])


def not_found_error(exc: StudentNotFoundError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


def conflict_error(exc: StudentConflictError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


@router.get("", response_model=StudentPage)
async def list_students(
    service: StudentServiceDependency,
    search: str | None = Query(default=None, max_length=200),
    department: str | None = Query(default=None, max_length=100),
    status_filter: Literal["Active", "Inactive", "Graduated", "Suspended"] | None = Query(
        default=None, alias="status"
    ),
    sort_by: Literal[
        "student_id",
        "first_name",
        "last_name",
        "email",
        "department",
        "program",
        "enrollment_date",
        "status",
        "created_at",
    ] = "student_id",
    sort_order: Literal["asc", "desc"] = "asc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
) -> StudentPage:
    return service.list(
        search=search,
        department=department,
        status=status_filter,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get("/{student_pk}", response_model=StudentResponse)
async def get_student(student_pk: int, service: StudentServiceDependency) -> StudentResponse:
    try:
        return StudentResponse.model_validate(service.get(student_pk))
    except StudentNotFoundError as exc:
        raise not_found_error(exc) from exc


@router.post("", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
async def create_student(data: StudentCreate, service: StudentServiceDependency) -> StudentResponse:
    try:
        return StudentResponse.model_validate(service.create(data))
    except StudentConflictError as exc:
        raise conflict_error(exc) from exc


@router.put("/{student_pk}", response_model=StudentResponse)
async def update_student(
    student_pk: int, data: StudentUpdate, service: StudentServiceDependency
) -> StudentResponse:
    try:
        return StudentResponse.model_validate(service.update(student_pk, data))
    except StudentNotFoundError as exc:
        raise not_found_error(exc) from exc
    except StudentConflictError as exc:
        raise conflict_error(exc) from exc


@router.delete("/{student_pk}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_student(student_pk: int, service: StudentServiceDependency) -> Response:
    try:
        service.delete(student_pk)
    except StudentNotFoundError as exc:
        raise not_found_error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
