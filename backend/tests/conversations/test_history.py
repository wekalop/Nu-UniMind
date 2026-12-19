"""Tests for GET /conversations and GET /conversations/{id}."""

from fastapi.testclient import TestClient

from tests.conversations.conftest import History


# Listing needs a token.
def test_list_requires_token(client: TestClient) -> None:
    response = client.get("/conversations")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# A token that is not a signed JWT is refused.
def test_list_rejects_an_invalid_token(client: TestClient) -> None:
    response = client.get("/conversations", headers={"Authorization": "Bearer real-token"})

    assert response.status_code == 401


# Newest first, by the time of the last message (or creation when there are none).
def test_list_returns_own_conversations_newest_first(history: History) -> None:
    response = history.client.get("/conversations", headers=history.student)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [c["id"] for c in body["conversations"]] == [
        history.ids["ml"],
        history.ids["transcript"],
        history.ids["load"],
    ]
    assert [c["mode"] for c in body["conversations"]] == ["academic", "docs", "academic"]
    assert body["conversations"][0]["message_count"] == 2
    assert body["conversations"][0]["updated_at"] > body["conversations"][0]["created_at"]


# Another student's conversations never show up.
def test_list_does_not_include_other_students_conversations(history: History) -> None:
    body = history.client.get("/conversations", headers=history.other).json()

    assert body["total"] == 1
    assert [c["id"] for c in body["conversations"]] == [history.ids["theirs"]]


# The mode filter keeps one assistant's conversations.
def test_list_filters_by_mode(history: History) -> None:
    body = history.client.get("/conversations?mode=docs", headers=history.student).json()

    assert body["total"] == 1
    assert body["conversations"][0]["id"] == history.ids["transcript"]


# An unknown mode is a validation error.
def test_list_rejects_unknown_mode(history: History) -> None:
    response = history.client.get("/conversations?mode=video", headers=history.student)

    assert response.status_code == 422


# A page keeps the full total.
def test_list_paginates_without_changing_total(history: History) -> None:
    body = history.client.get("/conversations?limit=1&offset=1", headers=history.student).json()

    assert body["total"] == 3
    assert [c["id"] for c in body["conversations"]] == [history.ids["transcript"]]


# The page size has a limit.
def test_list_rejects_out_of_range_limit(history: History) -> None:
    response = history.client.get("/conversations?limit=500", headers=history.student)

    assert response.status_code == 422


# A student with no conversations gets an empty list.
def test_empty_history_returns_empty_list(history: History) -> None:
    response = history.client.get("/conversations", headers=history.empty)

    assert response.status_code == 200
    assert response.json() == {"conversations": [], "total": 0}


# Opening a conversation returns its messages in order, with the answer's sources.
def test_detail_returns_messages_and_sources(history: History) -> None:
    response = history.client.get(f"/conversations/{history.ids['ml']}", headers=history.student)

    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "academic"
    assert [m["role"] for m in body["messages"]] == ["user", "assistant"]
    assert body["messages"][0]["sources"] == []
    source = body["messages"][1]["sources"][0]
    assert source["title"].startswith("Academic Bylaws")
    assert (source["page"], source["version"]) == (12, "2023")
    assert source["document_id"] == "bylaws-2023-art14"


# Another student's conversation looks the same as a missing one.
def test_detail_of_another_students_conversation_is_not_found(history: History) -> None:
    response = history.client.get(f"/conversations/{history.ids['ml']}", headers=history.other)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# An id that does not exist is a 404.
def test_detail_of_unknown_conversation_is_not_found(history: History) -> None:
    response = history.client.get("/conversations/999999999", headers=history.student)

    assert response.status_code == 404


# Opening needs a token.
def test_detail_requires_token(client: TestClient) -> None:
    assert client.get("/conversations/1").status_code == 401
