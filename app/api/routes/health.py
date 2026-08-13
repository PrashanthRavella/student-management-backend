from fastapi import APIRouter, Response, status
from sqlalchemy import text

from app.api.dependencies import DatabaseSession
from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health", summary="Check whether the API process is running")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/live", summary="Check whether the API process is alive")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", summary="Check whether the API and database are ready")
async def ready(database: DatabaseSession, response: Response) -> dict[str, str]:
    try:
        database.execute(text("SELECT 1"))
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready"}
    return {"status": "ready"}


@router.get("/version", summary="Show the deployed application release")
async def version() -> dict[str, str]:
    settings = get_settings()
    return {"version": settings.release_version, "commit": settings.release_commit}
