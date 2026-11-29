"""Tests for GET /conversations and GET /conversations/{id}."""

from fastapi.testclient import TestClient

from app.auth.service import create_access_token

STUDENT = {"Authorization": f"Bearer {create_access_token('STU-001')}"}
OTHER_STUDENT = {"Authorization": f"Bearer {create_access_token('STU-002')}"}
EMPTY_STUDENT = {"Authorization": f"Bearer {create_access_token('STU-EMPTY')}"}


def test_list_requires_token(client: TestClient) -> None:
    response = client.get("/conversations")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_list_rejects_non_mock_token(client: TestClient) -> None:
    response = client.get("/conversations", headers={"Authorization": "Bearer real-token"})

    assert response.status_code == 401


def test_list_returns_own_conversations_newest_first(client: TestClient) -> None:
    response = client.get("/conversations", headers=STUDENT)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [conversation["id"] for conversation in body["conversations"]] == [101, 102, 103]
    assert [conversation["mode"] for conversation in body["conversations"]] == [
        "academic",
        "docs",
        "academic",
    ]
    assert body["conversations"][0]["message_count"] == 2
    assert body["conversations"][0]["updated_at"] > body["conversations"][0]["created_at"]


def test_list_does_not_include_other_students_conversations(client: TestClient) -> None:
    response = client.get("/conversations", headers=OTHER_STUDENT)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [conversation["id"] for conversation in body["conversations"]] == [201]


def test_list_filters_by_mode(client: TestClient) -> None:
    response = client.get("/conversations?mode=docs", headers=STUDENT)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["conversations"][0]["id"] == 102


def test_list_rejects_unknown_mode(client: TestClient) -> None:
    response = client.get("/conversations?mode=video", headers=STUDENT)

    assert response.status_code == 422


def test_list_paginates_without_changing_total(client: TestClient) -> None:
    response = client.get("/conversations?limit=1&offset=1", headers=STUDENT)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert len(body["conversations"]) == 1
    assert body["conversations"][0]["id"] == 102


def test_list_rejects_out_of_range_limit(client: TestClient) -> None:
    response = client.get("/conversations?limit=500", headers=STUDENT)

    assert response.status_code == 422


def test_empty_history_returns_empty_list(client: TestClient) -> None:
    response = client.get("/conversations", headers=EMPTY_STUDENT)

    assert response.status_code == 200
    assert response.json() == {"conversations": [], "total": 0}


def test_detail_returns_messages_and_sources(client: TestClient) -> None:
    response = client.get("/conversations/101", headers=STUDENT)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 101
    assert body["mode"] == "academic"
    assert [message["role"] for message in body["messages"]] == ["user", "assistant"]
    assert body["messages"][0]["sources"] == []

    source = body["messages"][1]["sources"][0]
    assert source["title"].startswith("Academic Bylaws")
    assert source["page"] == 12
    assert source["version"] == "2023"
    assert source["document_id"] == "bylaws-2023-art14"


def test_detail_of_another_students_conversation_is_not_found(client: TestClient) -> None:
    response = client.get("/conversations/101", headers=OTHER_STUDENT)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_detail_of_unknown_conversation_is_not_found(client: TestClient) -> None:
    response = client.get("/conversations/9999", headers=STUDENT)

    assert response.status_code == 404


def test_detail_requires_token(client: TestClient) -> None:
    response = client.get("/conversations/101")

    assert response.status_code == 401
