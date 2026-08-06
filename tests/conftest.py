import os
from collections.abc import AsyncGenerator, Generator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session, sessionmaker

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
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
