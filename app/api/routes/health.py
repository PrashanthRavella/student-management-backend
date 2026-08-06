from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health", summary="Check whether the API process is running")
async def health() -> dict[str, str]:
    return {"status": "ok"}
