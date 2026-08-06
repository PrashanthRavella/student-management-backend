from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.student_service import StudentService

DatabaseSession = Annotated[Session, Depends(get_db)]


async def get_student_service(database: DatabaseSession) -> StudentService:
    return StudentService(database)


StudentServiceDependency = Annotated[StudentService, Depends(get_student_service)]
