from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select

from app.api.dependencies import AuthDependency, CsrfDependency, DatabaseSession, require_roles
from app.core.audit import add_audit_event
from app.core.config import get_settings
from app.core.security import hash_password, hash_token, new_token, verify_password
from app.models.auth import (
    AuditEvent,
    ParentStudentLink,
    TeacherStudentAssignment,
    User,
    UserSession,
)
from app.models.student import Student
from app.schemas.auth import AuthResponse, LoginRequest, UserCreate, UserResponse, UserStatusUpdate

router = APIRouter(prefix="/auth", tags=["authentication"])
users_router = APIRouter(prefix="/users", tags=["users"])
AdminDependency = Annotated[object, Depends(require_roles("Admin"))]
_login_attempts: dict[str, deque[datetime]] = defaultdict(deque)


def check_login_rate(request: Request, email: str) -> None:
    client = request.client.host if request.client else "unknown"
    key = f"{client}:{email.lower()}"
    now = datetime.now(timezone.utc)
    window = _login_attempts[key]
    while window and window[0] < now - timedelta(minutes=5):
        window.popleft()
    if len(window) >= 5:
        raise HTTPException(status_code=429, detail="Too many login attempts. Try again later.")
    window.append(now)


def set_auth_cookies(response: Response, session_token: str, csrf_token: str) -> None:
    settings = get_settings()
    common = {"secure": settings.secure_cookies, "samesite": "lax", "path": "/"}
    response.set_cookie(
        settings.session_cookie_name,
        session_token,
        httponly=True,
        max_age=settings.session_hours * 3600,
        **common,
    )
    response.set_cookie(
        settings.csrf_cookie_name,
        csrf_token,
        httponly=False,
        max_age=settings.session_hours * 3600,
        **common,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    data: LoginRequest, request: Request, response: Response, database: DatabaseSession
) -> AuthResponse:
    check_login_rate(request, str(data.email))
    user = database.scalar(select(User).where(func.lower(User.email) == str(data.email).lower()))
    if user is None or not verify_password(user.password_hash, data.password):
        add_audit_event(database, action="auth.login", outcome="failure")
        database.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        add_audit_event(database, action="auth.login", outcome="disabled", actor_user_id=user.id)
        database.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")
    session_token, csrf_token = new_token(), new_token()
    settings = get_settings()
    session = UserSession(
        user_id=user.id,
        token_hash=hash_token(session_token),
        csrf_hash=hash_token(csrf_token),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.session_hours),
    )
    user.last_login_at = datetime.now(timezone.utc)
    database.add(session)
    add_audit_event(database, action="auth.login", actor_user_id=user.id)
    database.commit()
    database.refresh(user)
    _login_attempts.pop(
        f"{request.client.host if request.client else 'unknown'}:{user.email}", None
    )
    set_auth_cookies(response, session_token, csrf_token)
    return AuthResponse(user=UserResponse.model_validate(user))


@router.get("/me", response_model=AuthResponse)
async def me(auth: AuthDependency) -> AuthResponse:
    return AuthResponse(user=UserResponse.model_validate(auth.user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response, database: DatabaseSession, auth: CsrfDependency) -> Response:
    auth.session.revoked_at = datetime.now(timezone.utc)
    add_audit_event(database, action="auth.logout", actor_user_id=auth.user.id)
    database.commit()
    settings = get_settings()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@users_router.get("", response_model=list[UserResponse])
async def list_users(
    database: DatabaseSession,
    _auth: AdminDependency,
) -> list[UserResponse]:
    return [
        UserResponse.model_validate(user)
        for user in database.scalars(select(User).order_by(User.email))
    ]


@users_router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    data: UserCreate,
    database: DatabaseSession,
    _auth: AdminDependency,
) -> UserResponse:
    email = str(data.email).lower()
    if database.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    student_ids = set(data.assigned_student_ids)
    if data.student_id is not None:
        student_ids.add(data.student_id)
    if student_ids:
        found = set(database.scalars(select(Student.id).where(Student.id.in_(student_ids))).all())
        if found != student_ids:
            raise HTTPException(status_code=422, detail="One or more student records do not exist")
    user = User(
        email=email,
        password_hash=hash_password(data.password),
        role=data.role,
        student_id=data.student_id,
    )
    database.add(user)
    database.flush()
    if data.role == "Teacher":
        database.add_all(
            TeacherStudentAssignment(teacher_id=user.id, student_id=student_id)
            for student_id in data.assigned_student_ids
        )
    if data.role == "Parent":
        database.add_all(
            ParentStudentLink(parent_id=user.id, student_id=student_id)
            for student_id in data.assigned_student_ids
        )
    add_audit_event(
        database,
        action="user.create",
        actor_user_id=_auth.user.id,
        target_type="user",
        target_id=user.id,
    )
    database.commit()
    database.refresh(user)
    return UserResponse.model_validate(user)


@users_router.patch("/{user_id}/status", response_model=UserResponse)
async def update_user_status(
    user_id: int,
    data: UserStatusUpdate,
    database: DatabaseSession,
    auth: AdminDependency,
) -> UserResponse:
    user = database.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == auth.user.id and not data.is_active:
        raise HTTPException(status_code=409, detail="You cannot disable your own account")
    user.is_active = data.is_active
    add_audit_event(
        database,
        action="user.status.update",
        actor_user_id=auth.user.id,
        target_type="user",
        target_id=user.id,
    )
    database.commit()
    database.refresh(user)
    return UserResponse.model_validate(user)


@users_router.get("/audit/events")
async def list_audit_events(
    database: DatabaseSession, _auth: AdminDependency
) -> list[dict[str, object]]:
    events = database.scalars(
        select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(100)
    ).all()
    return [
        {
            "id": event.id,
            "actor_user_id": event.actor_user_id,
            "action": event.action,
            "target_type": event.target_type,
            "target_id": event.target_id,
            "outcome": event.outcome,
            "created_at": event.created_at,
        }
        for event in events
    ]
