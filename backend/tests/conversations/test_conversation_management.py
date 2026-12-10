"""Tests for title generation, rename and delete."""

import pytest
from fastapi.testclient import TestClient

from app.auth.service import create_access_token
from app.conversations.service import DEFAULT_TITLE, TITLE_MAX_LENGTH, title_from_question

STUDENT = {"Authorization": f"Bearer {create_access_token('STU-001')}"}
OTHER_STUDENT = {"Authorization": f"Bearer {create_access_token('STU-002')}"}


def test_title_uses_the_first_question() -> None:
    assert (
        title_from_question("Can I take Machine Learning next semester?")
        == "Can I take Machine Learning next semester?"
    )


def test_title_collapses_whitespace() -> None:
    assert title_from_question("  How   many credits\ncan I take?  ") == (
        "How many credits can I take?"
    )


def test_title_shortens_a_long_question_at_a_word_boundary() -> None:
    question = (
        "Can I register for the applied artificial intelligence graduation project this term?"
    )

    title = title_from_question(question)

    assert len(title) <= TITLE_MAX_LENGTH + 1
    assert title.endswith("…")
    assert question.startswith(title[:-1])
    assert question[len(title) - 1] == " "


def test_title_hard_cuts_a_single_long_word() -> None:
    assert title_from_question("a" * 100) == f"{'a' * TITLE_MAX_LENGTH}…"


def test_blank_question_gets_a_default_title() -> None:
    assert title_from_question("  \n\t ") == DEFAULT_TITLE


def test_rename_updates_the_conversation(client: TestClient) -> None:
    before = client.get("/conversations/101", headers=STUDENT).json()

    response = client.patch(
        "/conversations/101",
        json={"title": "  Prerequisites for CSCI 305  "},
        headers=STUDENT,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 101
    assert body["title"] == "Prerequisites for CSCI 305"
    assert body["updated_at"] == before["updated_at"]
    assert body["message_count"] == 2

    detail = client.get("/conversations/101", headers=STUDENT).json()
    assert detail["title"] == "Prerequisites for CSCI 305"

    listing = client.get("/conversations", headers=STUDENT).json()
    titles = {
        conversation["id"]: conversation["title"] for conversation in listing["conversations"]
    }
    assert titles[101] == "Prerequisites for CSCI 305"


def test_rename_requires_token(client: TestClient) -> None:
    response = client.patch("/conversations/101", json={"title": "A new title"})

    assert response.status_code == 401


def test_rename_of_another_students_conversation_is_not_found(client: TestClient) -> None:
    response = client.patch(
        "/conversations/101",
        json={"title": "A new title"},
        headers=OTHER_STUDENT,
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_rename_of_unknown_conversation_is_not_found(client: TestClient) -> None:
    response = client.patch(
        "/conversations/9999",
        json={"title": "A new title"},
        headers=STUDENT,
    )

    assert response.status_code == 404


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_rename_rejects_invalid_titles(client: TestClient, title: str) -> None:
    response = client.patch("/conversations/101", json={"title": title}, headers=STUDENT)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_rename_accepts_a_title_at_the_limit(client: TestClient) -> None:
    title = "x" * 200

    response = client.patch("/conversations/101", json={"title": title}, headers=STUDENT)

    assert response.status_code == 200
    assert response.json()["title"] == title


def test_delete_removes_the_conversation(client: TestClient) -> None:
    response = client.delete("/conversations/103", headers=STUDENT)

    assert response.status_code == 204
    assert response.content == b""
    assert client.get("/conversations/103", headers=STUDENT).status_code == 404

    listing = client.get("/conversations", headers=STUDENT).json()
    assert [conversation["id"] for conversation in listing["conversations"]] == [101, 102]
    assert listing["total"] == 2


def test_delete_requires_token(client: TestClient) -> None:
    response = client.delete("/conversations/101")

    assert response.status_code == 401


def test_delete_of_another_students_conversation_is_not_found(client: TestClient) -> None:
    response = client.delete("/conversations/201", headers=STUDENT)

    assert response.status_code == 404
    assert client.get("/conversations/201", headers=OTHER_STUDENT).status_code == 200


def test_delete_of_unknown_conversation_is_not_found(client: TestClient) -> None:
    response = client.delete("/conversations/9999", headers=STUDENT)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_delete_twice_returns_not_found_the_second_time(client: TestClient) -> None:
    assert client.delete("/conversations/103", headers=STUDENT).status_code == 204
    assert client.delete("/conversations/103", headers=STUDENT).status_code == 404
