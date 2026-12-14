"""Tests for title generation, rename and delete."""

import pytest
from sqlalchemy import func, select

from app.conversations.service import DEFAULT_TITLE, TITLE_MAX_LENGTH, title_from_question
from app.db.models import Message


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


def test_rename_updates_the_conversation(history) -> None:
    client = history["client"]
    headers = history["headers"]
    conversation_id = history["c1"].id

    before = client.get(f"/conversations/{conversation_id}", headers=headers).json()

    response = client.patch(
        f"/conversations/{conversation_id}",
        json={"title": "  Prerequisites for CSCI 305  "},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == conversation_id
    assert body["title"] == "Prerequisites for CSCI 305"
    assert body["updated_at"] == before["updated_at"]
    assert body["message_count"] == 2

    detail = client.get(f"/conversations/{conversation_id}", headers=headers).json()
    assert detail["title"] == "Prerequisites for CSCI 305"

    listing = client.get("/conversations", headers=headers).json()
    titles = {
        conversation["id"]: conversation["title"] for conversation in listing["conversations"]
    }
    assert titles[conversation_id] == "Prerequisites for CSCI 305"


def test_rename_requires_token(history) -> None:
    response = history["client"].patch(
        f"/conversations/{history['c1'].id}", json={"title": "A new title"}
    )

    assert response.status_code == 401


def test_rename_of_another_students_conversation_is_not_found(history) -> None:
    response = history["client"].patch(
        f"/conversations/{history['c1'].id}",
        json={"title": "A new title"},
        headers=history["other_headers"],
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_rename_of_unknown_conversation_is_not_found(history) -> None:
    response = history["client"].patch(
        "/conversations/9999",
        json={"title": "A new title"},
        headers=history["headers"],
    )

    assert response.status_code == 404


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_rename_rejects_invalid_titles(history, title: str) -> None:
    response = history["client"].patch(
        f"/conversations/{history['c1'].id}",
        json={"title": title},
        headers=history["headers"],
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_rename_accepts_a_title_at_the_limit(history) -> None:
    title = "x" * 200

    response = history["client"].patch(
        f"/conversations/{history['c1'].id}",
        json={"title": title},
        headers=history["headers"],
    )

    assert response.status_code == 200
    assert response.json()["title"] == title


def test_delete_removes_the_conversation_and_its_messages(history) -> None:
    client = history["client"]
    headers = history["headers"]
    conversation_id = history["c3"].id

    response = client.delete(f"/conversations/{conversation_id}", headers=headers)

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/conversations/{conversation_id}", headers=headers).status_code == 404

    listing = client.get("/conversations", headers=headers).json()
    assert [conversation["id"] for conversation in listing["conversations"]] == [
        history["c1"].id,
        history["c2"].id,
    ]
    assert listing["total"] == 2
    left = history["db"].scalar(
        select(func.count()).select_from(Message).where(Message.conversation_id == conversation_id)
    )
    assert left == 0


def test_delete_requires_token(history) -> None:
    response = history["client"].delete(f"/conversations/{history['c1'].id}")

    assert response.status_code == 401


def test_delete_of_another_students_conversation_is_not_found(history) -> None:
    response = history["client"].delete(
        f"/conversations/{history['c4'].id}", headers=history["headers"]
    )

    assert response.status_code == 404
    assert (
        history["client"]
        .get(f"/conversations/{history['c4'].id}", headers=history["other_headers"])
        .status_code
        == 200
    )


def test_delete_of_unknown_conversation_is_not_found(history) -> None:
    response = history["client"].delete("/conversations/9999", headers=history["headers"])

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_delete_twice_returns_not_found_the_second_time(history) -> None:
    path = f"/conversations/{history['c3'].id}"

    assert history["client"].delete(path, headers=history["headers"]).status_code == 204
    assert history["client"].delete(path, headers=history["headers"]).status_code == 404
