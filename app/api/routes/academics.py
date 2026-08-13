from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.api.access import (
    accessible_student_ids,
    require_course_management,
    require_enrollment_management,
    require_student_access,
)
from app.api.dependencies import AuthDependency, CsrfDependency, DatabaseSession
from app.core.audit import add_audit_event
from app.models.academic import Course, Enrollment, GradeDetail
from app.models.auth import User
from app.models.student import Student
from app.schemas.academic import (
    CourseCreate,
    CourseResponse,
    EnrollmentCreate,
    EnrollmentResponse,
    GradeCreate,
    GradeResponse,
    StudentCourseDetail,
)

router = APIRouter(prefix="/courses", tags=["courses and grades"])


def course_response(database: DatabaseSession, course: Course) -> CourseResponse:
    teacher = database.get(User, course.teacher_id) if course.teacher_id else None
    count = (
        database.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == course.id))
        or 0
    )
    return CourseResponse(
        id=course.id,
        code=course.code,
        name=course.name,
        description=course.description,
        credits=course.credits,
        teacher_id=course.teacher_id,
        teacher_email=teacher.email if teacher else None,
        is_active=course.is_active,
        created_at=course.created_at,
        enrolled_students=count,
    )


@router.get("", response_model=list[CourseResponse])
async def list_courses(database: DatabaseSession, auth: AuthDependency) -> list[CourseResponse]:
    statement = select(Course).order_by(Course.code)
    if auth.user.role == "Teacher":
        statement = statement.where(Course.teacher_id == auth.user.id)
    elif auth.user.role in {"Student", "Parent"}:
        student_ids = accessible_student_ids(database, auth.user) or set()
        statement = (
            statement.join(Enrollment).where(Enrollment.student_id.in_(student_ids)).distinct()
        )
    return [course_response(database, course) for course in database.scalars(statement).all()]


@router.post("", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(
    data: CourseCreate, database: DatabaseSession, auth: CsrfDependency
) -> CourseResponse:
    if auth.user.role != "Admin":
        raise HTTPException(status_code=403, detail="Permission denied")
    if database.scalar(select(Course.id).where(func.lower(Course.code) == data.code.lower())):
        raise HTTPException(status_code=409, detail="Course code already exists")
    if data.teacher_id:
        teacher = database.get(User, data.teacher_id)
        if teacher is None or teacher.role != "Teacher":
            raise HTTPException(status_code=422, detail="teacher_id must identify a teacher")
    values = data.model_dump()
    values.update(code=data.code.strip().upper(), name=data.name.strip())
    course = Course(**values)
    database.add(course)
    database.flush()
    add_audit_event(
        database,
        action="course.create",
        actor_user_id=auth.user.id,
        target_type="course",
        target_id=course.id,
    )
    database.commit()
    database.refresh(course)
    return course_response(database, course)


@router.get("/{course_id}/enrollments", response_model=list[EnrollmentResponse])
async def list_enrollments(
    course_id: int, database: DatabaseSession, auth: AuthDependency
) -> list[EnrollmentResponse]:
    course = database.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    rows = database.execute(
        select(Enrollment, Student)
        .join(Student, Student.id == Enrollment.student_id)
        .where(Enrollment.course_id == course_id)
        .order_by(Student.last_name, Student.first_name)
    ).all()
    allowed = accessible_student_ids(database, auth.user)
    return [
        EnrollmentResponse(
            id=enrollment.id,
            course_id=enrollment.course_id,
            student_id=student.id,
            enrolled_at=enrollment.enrolled_at,
            student_name=f"{student.first_name} {student.last_name}",
            student_number=student.student_id,
        )
        for enrollment, student in rows
        if allowed is None or student.id in allowed
    ]


@router.post("/{course_id}/enrollments", response_model=EnrollmentResponse, status_code=201)
async def enroll_student(
    course_id: int,
    data: EnrollmentCreate,
    database: DatabaseSession,
    auth: CsrfDependency,
) -> EnrollmentResponse:
    require_course_management(database, auth.user, course_id)
    require_student_access(database, auth.user, data.student_id)
    student = database.get(Student, data.student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    if database.scalar(
        select(Enrollment.id).where(
            Enrollment.course_id == course_id, Enrollment.student_id == data.student_id
        )
    ):
        raise HTTPException(status_code=409, detail="Student is already enrolled")
    enrollment = Enrollment(course_id=course_id, student_id=data.student_id)
    database.add(enrollment)
    database.flush()
    add_audit_event(
        database,
        action="course.enroll",
        actor_user_id=auth.user.id,
        target_type="enrollment",
        target_id=enrollment.id,
    )
    database.commit()
    database.refresh(enrollment)
    return EnrollmentResponse(
        id=enrollment.id,
        course_id=course_id,
        student_id=student.id,
        enrolled_at=enrollment.enrolled_at,
        student_name=f"{student.first_name} {student.last_name}",
        student_number=student.student_id,
    )


@router.get("/students/{student_id}", response_model=list[StudentCourseDetail])
async def student_academics(
    student_id: int, database: DatabaseSession, auth: AuthDependency
) -> list[StudentCourseDetail]:
    require_student_access(database, auth.user, student_id)
    rows = database.execute(
        select(Enrollment, Course)
        .join(Course, Course.id == Enrollment.course_id)
        .where(Enrollment.student_id == student_id)
        .order_by(Course.code)
    ).all()
    result = []
    student = database.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    for enrollment, course in rows:
        grades = list(
            database.scalars(
                select(GradeDetail)
                .where(GradeDetail.enrollment_id == enrollment.id)
                .order_by(GradeDetail.graded_at.desc())
            ).all()
        )
        earned = sum(item.score for item in grades)
        possible = sum(item.maximum_score for item in grades)
        result.append(
            StudentCourseDetail(
                enrollment=EnrollmentResponse(
                    id=enrollment.id,
                    course_id=course.id,
                    student_id=student.id,
                    enrolled_at=enrollment.enrolled_at,
                    student_name=f"{student.first_name} {student.last_name}",
                    student_number=student.student_id,
                ),
                course=course_response(database, course),
                grades=[GradeResponse.model_validate(grade) for grade in grades],
                percentage=round(earned / possible * 100, 2) if possible else None,
            )
        )
    return result


@router.post("/enrollments/{enrollment_id}/grades", response_model=GradeResponse, status_code=201)
async def create_grade(
    enrollment_id: int,
    data: GradeCreate,
    database: DatabaseSession,
    auth: CsrfDependency,
) -> GradeResponse:
    require_enrollment_management(database, auth.user, enrollment_id)
    grade = GradeDetail(enrollment_id=enrollment_id, **data.model_dump())
    database.add(grade)
    database.flush()
    add_audit_event(
        database,
        action="grade.create",
        actor_user_id=auth.user.id,
        target_type="grade",
        target_id=grade.id,
    )
    database.commit()
    database.refresh(grade)
    return GradeResponse.model_validate(grade)
