import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.main import create_app

pytestmark = pytest.mark.anyio


async def test_health_endpoint(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_readiness_and_version_endpoints(client: AsyncClient) -> None:
    assert (await client.get("/live")).json() == {"status": "ok"}
    assert (await client.get("/ready")).json() == {"status": "ready"}
    version = (await client.get("/version")).json()
    assert version["version"]
    assert version["commit"]


async def test_api_documentation_is_available(client: AsyncClient) -> None:
    assert (await client.get("/docs")).status_code == 200
    assert (await client.get("/openapi.json")).status_code == 200


@pytest.fixture
def app_with_frontend(tmp_path) -> FastAPI:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<main>Student portal</main>", encoding="utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log('portal')", encoding="utf-8")
    return create_app(frontend_dir=tmp_path)


async def test_compiled_frontend_serves_root_and_client_routes(app_with_frontend: FastAPI) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app_with_frontend), base_url="http://testserver"
    ) as frontend_client:
        root_response = await frontend_client.get("/")
        client_route_response = await frontend_client.get("/students/123")

    assert root_response.status_code == 200
    assert "Student portal" in root_response.text
    assert client_route_response.status_code == 200
    assert "Student portal" in client_route_response.text


async def test_frontend_does_not_mask_api_or_health_routes(app_with_frontend: FastAPI) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app_with_frontend), base_url="http://testserver"
    ) as frontend_client:
        health_response = await frontend_client.get("/health")
        missing_api_response = await frontend_client.get("/api/v1/does-not-exist")
        documentation_response = await frontend_client.get("/docs")
        missing_documentation_response = await frontend_client.get("/docs/does-not-exist")
        missing_health_response = await frontend_client.get("/health/does-not-exist")

    assert health_response.json() == {"status": "ok"}
    assert missing_api_response.status_code == 404
    assert missing_api_response.headers["content-type"].startswith("application/json")
    assert documentation_response.status_code == 200
    assert missing_documentation_response.status_code == 404
    assert missing_documentation_response.headers["content-type"].startswith("application/json")
    assert missing_health_response.status_code == 404


async def test_compiled_frontend_serves_assets(app_with_frontend: FastAPI) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app_with_frontend), base_url="http://testserver"
    ) as frontend_client:
        response = await frontend_client.get("/assets/app.js")

    assert response.status_code == 200
    assert response.text == "console.log('portal')"
