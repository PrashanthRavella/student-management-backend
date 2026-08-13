from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import hash_token, tokens_match
from app.models.auth import User, UserSession
from app.services.student_service import StudentService

DatabaseSession = Annotated[Session, Depends(get_db)]


async def get_student_service(database: DatabaseSession) -> StudentService:
    return StudentService(database)


StudentServiceDependency = Annotated[StudentService, Depends(get_student_service)]


@dataclass
class AuthContext:
    user: User
    session: UserSession


async def get_auth_context(request: Request, database: DatabaseSession) -> AuthContext:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )
    session = database.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(raw_token))
    )
    now = datetime.now(timezone.utc)
    expires_at = session.expires_at if session else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if session is None or session.revoked_at is not None or expires_at is None or expires_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    user = database.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account unavailable")
    return AuthContext(user=user, session=session)


AuthDependency = Annotated[AuthContext, Depends(get_auth_context)]


async def require_csrf(request: Request, auth: AuthDependency) -> AuthContext:
    settings = get_settings()
    cookie_token = request.cookies.get(settings.csrf_cookie_name, "")
    header_token = request.headers.get("X-CSRF-Token", "")
    if not cookie_token or not header_token or cookie_token != header_token:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")
    if not tokens_match(header_token, auth.session.csrf_hash):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")
    return auth


CsrfDependency = Annotated[AuthContext, Depends(require_csrf)]


def require_roles(*roles: str):
    async def dependency(auth: AuthDependency) -> AuthContext:
        if auth.user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")
        return auth

    return dependency
