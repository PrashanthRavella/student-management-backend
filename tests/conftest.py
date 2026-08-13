import os
from collections.abc import AsyncGenerator, Generator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session, sessionmaker

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from app.core.database import Base, get_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models.academic import Course, Enrollment, GradeDetail  # noqa: E402
from app.models.auth import (  # noqa: E402
    AuditEvent,
    ParentStudentLink,
    TeacherStudentAssignment,
    User,
    UserSession,
)
from app.models.student import Student  # noqa: E402


@pytest.fixture(scope="session")
def test_session_factory(
    tmp_path_factory: pytest.TempPathFactory,
) -> Generator[sessionmaker[Session]]:
    configured_url = os.getenv("TEST_DATABASE_URL")
    database_url = (
        configured_url or f"sqlite+pysqlite:///{tmp_path_factory.mktemp('db') / 'test.db'}"
    )
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    test_engine = create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)
    Base.metadata.create_all(test_engine)
    factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    yield factory
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture
async def client(
    test_session_factory: sessionmaker[Session],
) -> AsyncGenerator[AsyncClient, None]:
    with test_session_factory() as cleanup_session:
        cleanup_session.execute(delete(AuditEvent))
        cleanup_session.execute(delete(GradeDetail))
        cleanup_session.execute(delete(Enrollment))
        cleanup_session.execute(delete(Course))
        cleanup_session.execute(delete(ParentStudentLink))
        cleanup_session.execute(delete(TeacherStudentAssignment))
        cleanup_session.execute(delete(UserSession))
        cleanup_session.execute(delete(User))
        cleanup_session.execute(delete(Student))
        cleanup_session.commit()

    async def override_database() -> AsyncGenerator[Session, None]:
        with test_session_factory() as database:
            yield database

    app.dependency_overrides[get_db] = override_database
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def admin_user(test_session_factory: sessionmaker[Session]) -> User:
    with test_session_factory() as database:
        user = User(
            email="admin@example.edu",
            password_hash=hash_password("SecureAdminPass123!"),
            role="Admin",
            is_active=True,
        )
        database.add(user)
        database.commit()
        database.refresh(user)
        database.expunge(user)
        return user


@pytest.fixture
async def admin_client(client: AsyncClient, admin_user: User) -> AsyncClient:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": admin_user.email, "password": "SecureAdminPass123!"},
    )
    assert response.status_code == 200
    csrf = client.cookies.get("student_portal_csrf")
    client.headers["X-CSRF-Token"] = csrf
    return client


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def student_payload() -> dict[str, str | None]:
    return {
        "student_id": "STU9001",
        "first_name": "Prashanth",
        "last_name": "Rao",
        "email": "prashanth.rao@example.edu",
        "phone": "+1-555-0123",
        "date_of_birth": "2001-05-12",
        "department": "Computer Science",
        "program": "BSc Computer Science",
        "enrollment_date": "2025-08-20",
        "status": "Active",
    }
