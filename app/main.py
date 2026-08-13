import mimetypes
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.api.routes import academics, auth, dashboard, health, students
from app.core.config import get_settings

_BACKEND_ROUTE_PREFIXES = frozenset(
    {"api", "docs", "health", "live", "openapi.json", "ready", "redoc", "version"}
)


def _add_frontend_routes(application: FastAPI, frontend_dir: Path) -> None:
    """Serve a compiled Vite application without masking API failures."""
    index_file = frontend_dir / "index.html"
    if not index_file.is_file():
        return

    frontend_files = {
        path.relative_to(frontend_dir).as_posix(): path.read_bytes()
        for path in frontend_dir.rglob("*")
        if path.is_file()
    }
    index_content = frontend_files["index.html"]

    @application.get("/{full_path:path}", include_in_schema=False)
    async def serve_frontend(full_path: str) -> Response:
        root_segment = full_path.partition("/")[0]
        if root_segment in _BACKEND_ROUTE_PREFIXES:
            raise HTTPException(status_code=404, detail="Not Found")

        if full_path in frontend_files:
            content = frontend_files[full_path]
            media_type, _ = mimetypes.guess_type(full_path)
            return Response(content, media_type=media_type or "application/octet-stream")
        return Response(index_content, media_type="text/html")


def create_app(frontend_dir: Path | None = None) -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        description="Role-scoped student, course, grade, and account management API.",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(health.router)
    application.include_router(auth.router, prefix="/api/v1")
    application.include_router(auth.users_router, prefix="/api/v1")
    application.include_router(students.router, prefix="/api/v1")
    application.include_router(dashboard.router, prefix="/api/v1")
    application.include_router(academics.router, prefix="/api/v1")
    _add_frontend_routes(
        application,
        frontend_dir or Path(__file__).resolve().parent.parent / "static",
    )
    return application


app = create_app()
