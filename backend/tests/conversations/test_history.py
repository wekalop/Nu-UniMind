"""Tests for GET /conversations and GET /conversations/{id}."""

from fastapi.testclient import TestClient


def test_list_requires_token(history) -> None:
    client: TestClient = history["client"]

    response = client.get("/conversations")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_list_rejects_non_mock_token(history) -> None:
    client: TestClient = history["client"]

    response = client.get("/conversations", headers={"Authorization": "Bearer real-token"})

    assert response.status_code == 401


def test_list_returns_own_conversations_newest_first(history) -> None:
    response = history["client"].get("/conversations", headers=history["headers"])

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [conversation["id"] for conversation in body["conversations"]] == [
        history["c1"].id,
        history["c2"].id,
        history["c3"].id,
    ]
    assert [conversation["mode"] for conversation in body["conversations"]] == [
        "academic",
        "docs",
        "academic",
    ]
    assert body["conversations"][0]["message_count"] == 2
    assert body["conversations"][0]["updated_at"] > body["conversations"][0]["created_at"]


def test_list_does_not_include_other_students_conversations(history) -> None:
    response = history["client"].get("/conversations", headers=history["other_headers"])

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [conversation["id"] for conversation in body["conversations"]] == [history["c4"].id]


def test_list_filters_by_mode(history) -> None:
    response = history["client"].get("/conversations?mode=docs", headers=history["headers"])

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["conversations"][0]["id"] == history["c2"].id


def test_list_rejects_unknown_mode(history) -> None:
    response = history["client"].get("/conversations?mode=video", headers=history["headers"])

    assert response.status_code == 422


def test_list_paginates_without_changing_total(history) -> None:
    response = history["client"].get("/conversations?limit=1&offset=1", headers=history["headers"])

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert len(body["conversations"]) == 1
    assert body["conversations"][0]["id"] == history["c2"].id


def test_list_rejects_out_of_range_limit(history) -> None:
    response = history["client"].get("/conversations?limit=500", headers=history["headers"])

    assert response.status_code == 422


def test_empty_history_returns_empty_list(history) -> None:
    response = history["client"].get("/conversations", headers=history["empty_headers"])

    assert response.status_code == 200
    assert response.json() == {"conversations": [], "total": 0}


def test_detail_returns_messages_and_sources(history) -> None:
    response = history["client"].get(
        f"/conversations/{history['c1'].id}", headers=history["headers"]
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == history["c1"].id
    assert body["mode"] == "academic"
    assert [message["role"] for message in body["messages"]] == ["user", "assistant"]
    assert body["messages"][0]["sources"] == []

    source = body["messages"][1]["sources"][0]
    assert source["title"].startswith("Academic Bylaws")
    assert source["page"] == 12
    assert source["version"] == "2023"
    assert source["document_id"] == "bylaws-2023-art14"


def test_detail_of_another_students_conversation_is_not_found(history) -> None:
    response = history["client"].get(
        f"/conversations/{history['c1'].id}", headers=history["other_headers"]
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_detail_of_unknown_conversation_is_not_found(history) -> None:
    response = history["client"].get("/conversations/9999", headers=history["headers"])

    assert response.status_code == 404


def test_detail_requires_token(history) -> None:
    response = history["client"].get(f"/conversations/{history['c1'].id}")

    assert response.status_code == 401
