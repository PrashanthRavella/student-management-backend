from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.models.auth import User, UserSession

pytestmark = pytest.mark.anyio


async def login(client: AsyncClient, email: str, password: str) -> None:
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    client.headers["X-CSRF-Token"] = client.cookies.get("student_portal_csrf")


async def test_login_logout_and_protected_endpoint(client: AsyncClient, admin_user: User) -> None:
    assert (await client.get("/api/v1/students")).status_code == 401
    wrong = await client.post(
        "/api/v1/auth/login", json={"email": admin_user.email, "password": "WrongPassword!"}
    )
    assert wrong.status_code == 401
    await login(client, admin_user.email, "SecureAdminPass123!")
    assert (await client.get("/api/v1/auth/me")).json()["user"]["role"] == "Admin"
    assert (await client.post("/api/v1/auth/logout")).status_code == 204
    assert (await client.get("/api/v1/students")).status_code == 401


async def test_disabled_user_cannot_login(
    client: AsyncClient, test_session_factory: sessionmaker[Session]
) -> None:
    with test_session_factory() as database:
        database.add(
            User(
                email="disabled@example.edu",
                password_hash=hash_password("DisabledPass123!"),
                role="Teacher",
                is_active=False,
            )
        )
        database.commit()
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "disabled@example.edu", "password": "DisabledPass123!"},
    )
    assert response.status_code == 403


async def test_unknown_user_and_expired_session(
    client: AsyncClient,
    admin_user: User,
    test_session_factory: sessionmaker[Session],
) -> None:
    unknown = await client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@example.edu", "password": "UnknownPassword123!"},
    )
    assert unknown.status_code == 401
    await login(client, admin_user.email, "SecureAdminPass123!")
    with test_session_factory() as database:
        session = database.query(UserSession).filter_by(user_id=admin_user.id).one()
        session.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        database.commit()
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_state_change_requires_csrf(client: AsyncClient, admin_user: User) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": admin_user.email, "password": "SecureAdminPass123!"},
    )
    assert response.status_code == 200
    assert (await client.post("/api/v1/auth/logout")).status_code == 403


async def test_admin_can_view_security_activity(admin_client: AsyncClient) -> None:
    response = await admin_client.get("/api/v1/users/audit/events")
    assert response.status_code == 200
    assert response.json()[0]["action"] == "auth.login"


async def test_teacher_student_parent_scoping_and_grade_permissions(
    admin_client: AsyncClient,
    student_payload: dict[str, str | None],
    test_session_factory: sessionmaker[Session],
) -> None:
    first = (await admin_client.post("/api/v1/students", json=student_payload)).json()
    second_payload = {**student_payload, "student_id": "STU9002", "email": "two@example.edu"}
    second = (await admin_client.post("/api/v1/students", json=second_payload)).json()

    for payload in (
        {
            "email": "teacher@example.edu",
            "password": "TeacherPassword123!",
            "role": "Teacher",
            "assigned_student_ids": [first["id"]],
        },
        {
            "email": "student@example.edu",
            "password": "StudentPassword123!",
            "role": "Student",
            "student_id": first["id"],
        },
        {
            "email": "parent@example.edu",
            "password": "ParentPassword123!",
            "role": "Parent",
            "assigned_student_ids": [first["id"]],
        },
    ):
        assert (await admin_client.post("/api/v1/users", json=payload)).status_code == 201

    with test_session_factory() as database:
        teacher = database.query(User).filter_by(email="teacher@example.edu").one()
        course_payload = {
            "code": "CS101",
            "name": "Computer Science Foundations",
            "credits": 3,
            "teacher_id": teacher.id,
        }
    course = (await admin_client.post("/api/v1/courses", json=course_payload)).json()

    await login(admin_client, "teacher@example.edu", "TeacherPassword123!")
    scoped = (await admin_client.get("/api/v1/students")).json()
    assert [item["id"] for item in scoped["items"]] == [first["id"]]
    assert (await admin_client.get(f"/api/v1/students/{second['id']}")).status_code == 403
    enrollment = await admin_client.post(
        f"/api/v1/courses/{course['id']}/enrollments", json={"student_id": first["id"]}
    )
    assert enrollment.status_code == 201
    grade = await admin_client.post(
        f"/api/v1/courses/enrollments/{enrollment.json()['id']}/grades",
        json={"title": "Midterm", "score": 88, "maximum_score": 100, "feedback": "Good work"},
    )
    assert grade.status_code == 201

    await login(admin_client, "student@example.edu", "StudentPassword123!")
    academics = await admin_client.get(f"/api/v1/courses/students/{first['id']}")
    assert academics.status_code == 200
    assert academics.json()[0]["percentage"] == 88
    assert (await admin_client.get(f"/api/v1/courses/students/{second['id']}")).status_code == 403
    assert (
        await admin_client.post(
            f"/api/v1/courses/enrollments/{enrollment.json()['id']}/grades",
            json={"title": "Final", "score": 90, "maximum_score": 100},
        )
    ).status_code == 403

    await login(admin_client, "parent@example.edu", "ParentPassword123!")
    assert (await admin_client.get(f"/api/v1/courses/students/{first['id']}")).status_code == 200
    assert (await admin_client.get(f"/api/v1/students/{second['id']}")).status_code == 403
