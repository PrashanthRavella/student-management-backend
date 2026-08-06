from fastapi import APIRouter

from app.api.dependencies import StudentServiceDependency
from app.schemas.student import DashboardSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
async def dashboard_summary(service: StudentServiceDependency) -> DashboardSummary:
    return service.dashboard()
