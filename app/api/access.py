from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.academic import Course, Enrollment
from app.models.auth import ParentStudentLink, TeacherStudentAssignment, User


def accessible_student_ids(database: Session, user: User) -> set[int] | None:
    if user.role == "Admin":
        return None
    if user.role == "Teacher":
        return set(
            database.scalars(
                select(TeacherStudentAssignment.student_id).where(
                    TeacherStudentAssignment.teacher_id == user.id
                )
            ).all()
        )
    if user.role == "Student":
        return {user.student_id} if user.student_id is not None else set()
    if user.role == "Parent":
        return set(
            database.scalars(
                select(ParentStudentLink.student_id).where(ParentStudentLink.parent_id == user.id)
            ).all()
        )
    return set()


def require_student_access(database: Session, user: User, student_id: int) -> None:
    allowed = accessible_student_ids(database, user)
    if allowed is not None and student_id not in allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")


def require_course_management(database: Session, user: User, course_id: int) -> Course:
    course = database.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    if user.role != "Admin" and not (user.role == "Teacher" and course.teacher_id == user.id):
        raise HTTPException(status_code=403, detail="Permission denied")
    return course


def require_enrollment_management(database: Session, user: User, enrollment_id: int) -> Enrollment:
    enrollment = database.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=404, detail="Enrollment not found")
    require_course_management(database, user, enrollment.course_id)
    require_student_access(database, user, enrollment.student_id)
    return enrollment
