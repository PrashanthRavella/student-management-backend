from fastapi import APIRouter

from app.api.access import accessible_student_ids
from app.api.dependencies import AuthDependency, StudentServiceDependency
from app.schemas.student import DashboardSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
async def dashboard_summary(
    service: StudentServiceDependency, auth: AuthDependency
) -> DashboardSummary:
    return service.dashboard(accessible_student_ids(service.database, auth.user))
