"""Tests for title generation, rename and delete."""

import pytest
from fastapi.testclient import TestClient

from app.conversations import service
from app.conversations.service import (
    DEFAULT_TITLE,
    TITLE_MAX_LENGTH,
    TITLE_PROMPT,
    generate_title,
    title_from_question,
)
from tests.conversations.conftest import History


# The compact title asks the LLM for a concept label from the first question.
def test_generate_title_asks_for_a_compact_concept(monkeypatch) -> None:
    calls = []

    def fake_generate(system: str, prompt: str) -> str:
        calls.append((system, prompt))
        return "Operating Systems course requirements"

    monkeypatch.setattr(service.llm, "generate", fake_generate)

    question = "hi, what do I need to finish to take operating systems course"
    title = generate_title(question)

    assert title == "Operating Systems course requirements"
    assert len(title) <= TITLE_MAX_LENGTH
    assert calls == [(TITLE_PROMPT, f"Student question: {question}")]


# The LLM reply is reduced to one plain title line.
def test_generate_title_cleans_the_llm_reply(monkeypatch) -> None:
    monkeypatch.setattr(
        service.llm,
        "generate",
        lambda system, prompt: 'Title: "Operating   Systems requirements".\nExtra line',
    )

    assert generate_title("hi, operating systems?") == "Operating Systems requirements"


# A long generated title is capped at a word boundary.
def test_generate_title_shortens_a_long_llm_reply(monkeypatch) -> None:
    reply = "Registering for the applied artificial intelligence graduation project"
    monkeypatch.setattr(service.llm, "generate", lambda system, prompt: reply)

    title = generate_title("Can I register for the graduation project?")

    assert len(title) <= TITLE_MAX_LENGTH + 1
    assert title.endswith("…")


# A failed title call keeps the chat saveable with the deterministic fallback.
def test_generate_title_falls_back_when_the_llm_fails(monkeypatch) -> None:
    def fail(system: str, prompt: str) -> str:
        raise RuntimeError("LLM unavailable")

    monkeypatch.setattr(service.llm, "generate", fail)

    assert (
        generate_title("  How   many credits\ncan I take?  ")
        == title_from_question("  How   many credits\ncan I take?  ")
        == "How many credits can I take?"
    )


# An empty LLM reply also falls back.
def test_generate_title_falls_back_on_an_empty_reply(monkeypatch) -> None:
    monkeypatch.setattr(service.llm, "generate", lambda system, prompt: "  \n")

    assert generate_title("Can I take ML?") == "Can I take ML?"


# A blank question is the default title without calling the LLM.
def test_generate_title_skips_the_llm_for_a_blank_question(monkeypatch) -> None:
    def unexpected(system: str, prompt: str) -> str:
        pytest.fail("The LLM should not be called for a blank question")

    monkeypatch.setattr(service.llm, "generate", unexpected)

    assert generate_title("  \n\t ") == DEFAULT_TITLE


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


# Renaming changes the title everywhere but keeps the last-message time.
def test_rename_updates_the_conversation(history: History) -> None:
    url = f"/conversations/{history.ids['ml']}"
    before = history.client.get(url, headers=history.student).json()

    response = history.client.patch(
        url, json={"title": "  Prerequisites for CSCI 305  "}, headers=history.student
    )

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Prerequisites for CSCI 305"
    assert body["updated_at"] == before["updated_at"]
    assert body["message_count"] == 2
    detail = history.client.get(url, headers=history.student).json()
    assert detail["title"] == "Prerequisites for CSCI 305"
    listing = history.client.get("/conversations", headers=history.student).json()
    titles = {c["id"]: c["title"] for c in listing["conversations"]}
    assert titles[history.ids["ml"]] == "Prerequisites for CSCI 305"


# Renaming needs a token.
def test_rename_requires_token(client: TestClient) -> None:
    assert client.patch("/conversations/1", json={"title": "A new title"}).status_code == 401


# Another student's conversation cannot be renamed.
def test_rename_of_another_students_conversation_is_not_found(history: History) -> None:
    response = history.client.patch(
        f"/conversations/{history.ids['ml']}", json={"title": "A new title"}, headers=history.other
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# An unknown id cannot be renamed.
def test_rename_of_unknown_conversation_is_not_found(history: History) -> None:
    response = history.client.patch(
        "/conversations/999999999", json={"title": "A new title"}, headers=history.student
    )

    assert response.status_code == 404


# Blank and too-long titles are refused.
@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_rename_rejects_invalid_titles(history: History, title: str) -> None:
    response = history.client.patch(
        f"/conversations/{history.ids['ml']}", json={"title": title}, headers=history.student
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


# A 200-character title is the limit and is accepted.
def test_rename_accepts_a_title_at_the_limit(history: History) -> None:
    title = "x" * 200

    response = history.client.patch(
        f"/conversations/{history.ids['ml']}", json={"title": title}, headers=history.student
    )

    assert response.status_code == 200
    assert response.json()["title"] == title


# Deleting removes the conversation from the list and from GET.
def test_delete_removes_the_conversation(history: History) -> None:
    url = f"/conversations/{history.ids['load']}"

    response = history.client.delete(url, headers=history.student)

    assert response.status_code == 204
    assert response.content == b""
    assert history.client.get(url, headers=history.student).status_code == 404
    listing = history.client.get("/conversations", headers=history.student).json()
    assert [c["id"] for c in listing["conversations"]] == [
        history.ids["ml"],
        history.ids["transcript"],
    ]
    assert listing["total"] == 2


# Deleting a conversation with messages removes its messages too.
def test_delete_removes_the_messages(history: History, db) -> None:
    from sqlalchemy import func, select

    from app.db.models import Message

    history.client.delete(f"/conversations/{history.ids['ml']}", headers=history.student)

    count = db.scalar(select(func.count()).where(Message.conversation_id == history.ids["ml"]))
    assert count == 0


# Deleting needs a token.
def test_delete_requires_token(client: TestClient) -> None:
    assert client.delete("/conversations/1").status_code == 401


# Another student's conversation cannot be deleted, and stays.
def test_delete_of_another_students_conversation_is_not_found(history: History) -> None:
    url = f"/conversations/{history.ids['theirs']}"

    assert history.client.delete(url, headers=history.student).status_code == 404
    assert history.client.get(url, headers=history.other).status_code == 200


# An unknown id cannot be deleted.
def test_delete_of_unknown_conversation_is_not_found(history: History) -> None:
    response = history.client.delete("/conversations/999999999", headers=history.student)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# The second delete of the same conversation is a 404.
def test_delete_twice_returns_not_found_the_second_time(history: History) -> None:
    url = f"/conversations/{history.ids['load']}"

    assert history.client.delete(url, headers=history.student).status_code == 204
    assert history.client.delete(url, headers=history.student).status_code == 404
