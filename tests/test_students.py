from copy import deepcopy

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.anyio


async def create_student(client: AsyncClient, payload: dict[str, str | None]) -> dict[str, object]:
    response = await client.post("/api/v1/students", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def test_create_valid_student(
    admin_client: AsyncClient, student_payload: dict[str, str | None]
) -> None:
    student = await create_student(admin_client, student_payload)
    assert student["student_id"] == "STU9001"
    assert student["email"] == "prashanth.rao@example.edu"
    assert isinstance(student["id"], int)


async def test_reject_invalid_email(
    admin_client: AsyncClient, student_payload: dict[str, str | None]
) -> None:
    student_payload["email"] = "not-an-email"
    response = await admin_client.post("/api/v1/students", json=student_payload)
    assert response.status_code == 422


async def test_reject_duplicate_student_id(
    admin_client: AsyncClient, student_payload: dict[str, str | None]
) -> None:
    await create_student(admin_client, student_payload)
    duplicate = deepcopy(student_payload)
    duplicate["email"] = "another.student@example.edu"
    response = await admin_client.post("/api/v1/students", json=duplicate)
    assert response.status_code == 409
    assert "Student ID" in response.json()["detail"]


async def test_reject_duplicate_email_case_insensitively(
    admin_client: AsyncClient, student_payload: dict[str, str | None]
) -> None:
    await create_student(admin_client, student_payload)
    duplicate = deepcopy(student_payload)
    duplicate["student_id"] = "STU9002"
    duplicate["email"] = "PRASHANTH.RAO@EXAMPLE.EDU"
    response = await admin_client.post("/api/v1/students", json=duplicate)
    assert response.status_code == 409
    assert "Email" in response.json()["detail"]


async def test_list_search_filter_sort_and_paginate(
    admin_client: AsyncClient, student_payload: dict[str, str | None]
) -> None:
    client = admin_client
    await create_student(client, student_payload)
    second = deepcopy(student_payload)
    second.update(
        {
            "student_id": "STU9002",
            "first_name": "Maya",
            "email": "maya@example.edu",
            "department": "Data Science",
            "status": "Graduated",
        }
    )
    await create_student(client, second)

    listed = await client.get(
        "/api/v1/students?page=1&page_size=1&sort_by=first_name&sort_order=asc"
    )
    assert listed.status_code == 200
    assert listed.json()["total_items"] == 2
    assert listed.json()["total_pages"] == 2
    assert len(listed.json()["items"]) == 1
    assert listed.json()["items"][0]["first_name"] == "Maya"

    searched = await client.get("/api/v1/students", params={"search": "PRASHANTH"})
    assert searched.json()["total_items"] == 1
    assert searched.json()["items"][0]["student_id"] == "STU9001"

    filtered = await client.get(
        "/api/v1/students", params={"department": "data science", "status": "Graduated"}
    )
    assert filtered.json()["total_items"] == 1
    assert filtered.json()["items"][0]["student_id"] == "STU9002"


async def test_get_student_and_missing_student(
    admin_client: AsyncClient, student_payload: dict[str, str | None]
) -> None:
    client = admin_client
    created = await create_student(client, student_payload)
    response = await client.get(f"/api/v1/students/{created['id']}")
    assert response.status_code == 200
    assert response.json()["first_name"] == "Prashanth"

    missing = await client.get("/api/v1/students/999999")
    assert missing.status_code == 404
    assert "not found" in missing.json()["detail"]


async def test_update_student(
    admin_client: AsyncClient, student_payload: dict[str, str | None]
) -> None:
    client = admin_client
    created = await create_student(client, student_payload)
    student_payload.update({"first_name": "Updated", "status": "Inactive"})
    response = await client.put(f"/api/v1/students/{created['id']}", json=student_payload)
    assert response.status_code == 200
    assert response.json()["first_name"] == "Updated"
    assert response.json()["status"] == "Inactive"


async def test_delete_student(
    admin_client: AsyncClient, student_payload: dict[str, str | None]
) -> None:
    client = admin_client
    created = await create_student(client, student_payload)
    response = await client.delete(f"/api/v1/students/{created['id']}")
    assert response.status_code == 204
    assert (await client.get(f"/api/v1/students/{created['id']}")).status_code == 404


async def test_dashboard_summary(
    admin_client: AsyncClient, student_payload: dict[str, str | None]
) -> None:
    client = admin_client
    await create_student(client, student_payload)
    second = deepcopy(student_payload)
    second.update(
        {
            "student_id": "STU9002",
            "email": "graduate@example.edu",
            "department": "Data Science",
            "status": "Graduated",
        }
    )
    await create_student(client, second)
    response = await client.get("/api/v1/dashboard/summary")
    assert response.status_code == 200
    summary = response.json()
    assert summary["total_students"] == 2
    assert summary["active_students"] == 1
    assert summary["graduated_students"] == 1
    assert summary["new_students_this_month"] == 2
    assert {item["department"] for item in summary["students_by_department"]} == {
        "Computer Science",
        "Data Science",
    }
