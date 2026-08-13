from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.access import accessible_student_ids, require_student_access
from app.api.dependencies import AuthDependency, CsrfDependency, StudentServiceDependency
from app.core.audit import add_audit_event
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
    auth: AuthDependency,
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
        allowed_ids=accessible_student_ids(service.database, auth.user),
    )


@router.get("/{student_pk}", response_model=StudentResponse)
async def get_student(
    student_pk: int, service: StudentServiceDependency, auth: AuthDependency
) -> StudentResponse:
    require_student_access(service.database, auth.user, student_pk)
    try:
        return StudentResponse.model_validate(service.get(student_pk))
    except StudentNotFoundError as exc:
        raise not_found_error(exc) from exc


@router.post("", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
async def create_student(
    data: StudentCreate, service: StudentServiceDependency, auth: CsrfDependency
) -> StudentResponse:
    if auth.user.role != "Admin":
        raise HTTPException(status_code=403, detail="Permission denied")
    try:
        student = service.create(data)
        add_audit_event(
            service.database,
            action="student.create",
            actor_user_id=auth.user.id,
            target_type="student",
            target_id=student.id,
        )
        service.database.commit()
        return StudentResponse.model_validate(student)
    except StudentConflictError as exc:
        raise conflict_error(exc) from exc


@router.put("/{student_pk}", response_model=StudentResponse)
async def update_student(
    student_pk: int,
    data: StudentUpdate,
    service: StudentServiceDependency,
    auth: CsrfDependency,
) -> StudentResponse:
    if auth.user.role != "Admin":
        raise HTTPException(status_code=403, detail="Permission denied")
    try:
        student = service.update(student_pk, data)
        add_audit_event(
            service.database,
            action="student.update",
            actor_user_id=auth.user.id,
            target_type="student",
            target_id=student.id,
        )
        service.database.commit()
        return StudentResponse.model_validate(student)
    except StudentNotFoundError as exc:
        raise not_found_error(exc) from exc
    except StudentConflictError as exc:
        raise conflict_error(exc) from exc


@router.delete("/{student_pk}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_student(
    student_pk: int, service: StudentServiceDependency, auth: CsrfDependency
) -> Response:
    if auth.user.role != "Admin":
        raise HTTPException(status_code=403, detail="Permission denied")
    try:
        service.delete(student_pk)
    except StudentNotFoundError as exc:
        raise not_found_error(exc) from exc
    add_audit_event(
        service.database,
        action="student.delete",
        actor_user_id=auth.user.id,
        target_type="student",
        target_id=student_pk,
    )
    service.database.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
