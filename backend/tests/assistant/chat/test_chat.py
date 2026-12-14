import json

import pytest

from app.assistant.chat.service import EXAMPLE_ANSWERS
from app.assistant.rag import pipeline
from app.core.errors import AppError


@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_chat_returns_the_pipeline_answer_and_saves_it(chat, monkeypatch, mode):
    calls = []
    monkeypatch.setattr(
        pipeline, "answer", lambda question, m: calls.append((question, m)) or EXAMPLE_ANSWERS[m]
    )

    response = chat["client"].post(
        "/chat", json={"mode": mode, "question": "Hi"}, headers=chat["headers"]
    )

    assert response.status_code == 200
    body = response.json()
    assert calls == [("Hi", mode)]
    assert {"title", "page", "version"} <= set(body["sources"][0])
    assert body["conversation_id"] > 0
    assert body["conversation_title"] == "Hi"

    history = chat["client"].get("/conversations", headers=chat["headers"]).json()
    assert history["total"] == 1
    assert history["conversations"][0]["id"] == body["conversation_id"]
    assert history["conversations"][0]["message_count"] == 2

    detail = (
        chat["client"]
        .get(f"/conversations/{body['conversation_id']}", headers=chat["headers"])
        .json()
    )
    assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][0]["content"] == "Hi"
    assert detail["messages"][1]["content"] == EXAMPLE_ANSWERS[mode].answer
    assert detail["messages"][1]["sources"] == [
        source.model_dump() for source in EXAMPLE_ANSWERS[mode].sources
    ]


def test_chat_reports_an_unavailable_pipeline_without_saving(chat, monkeypatch):
    # Stand-in for a pipeline whose LLM is down.
    def down(question, mode):
        raise AppError("The assistant is unavailable.", code="llm_unavailable", status_code=503)

    monkeypatch.setattr(pipeline, "answer", down)

    response = chat["client"].post(
        "/chat", json={"mode": "academic", "question": "Hi"}, headers=chat["headers"]
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"
    assert chat["client"].get("/conversations", headers=chat["headers"]).json()["total"] == 0


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer not-a-token"}])
def test_chat_requires_valid_token(chat, headers):
    response = chat["client"].post(
        "/chat", json={"mode": "docs", "question": "Hi"}, headers=headers
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_chat_rejects_unknown_mode(chat):
    response = chat["client"].post(
        "/chat", json={"mode": "other", "question": "Hi"}, headers=chat["headers"]
    )

    assert response.status_code == 422


def test_chat_rejects_an_invalid_conversation_id(chat):
    response = chat["client"].post(
        "/chat",
        json={"mode": "academic", "question": "Hi", "conversation_id": 0},
        headers=chat["headers"],
    )

    assert response.status_code == 422


@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_chat_stream_sends_json_events_then_saves_the_final_answer(chat, monkeypatch, mode):
    def chunks(question, chosen_mode):
        assert (question, chosen_mode) == ("Hi", mode)
        yield 'Hello "student"\nأهلاً'
        yield EXAMPLE_ANSWERS[mode]

    monkeypatch.setattr(pipeline, "stream", chunks)
    response = chat["client"].post(
        "/chat",
        json={"mode": mode, "question": "Hi", "stream": True},
        headers=chat["headers"],
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    events = response.text.strip().split("\n\n")
    assert events[0].startswith("event: delta\ndata: ")
    assert json.loads(events[0].split("data: ", 1)[1]) == {"text": 'Hello "student"\nأهلاً'}
    assert events[1].startswith("event: done\ndata: ")
    done = json.loads(events[1].split("data: ", 1)[1])
    assert done["conversation_id"] > 0
    assert done["conversation_title"] == "Hi"
    assert done["answer"] == EXAMPLE_ANSWERS[mode].answer

    history = chat["client"].get("/conversations", headers=chat["headers"]).json()
    assert history["total"] == 1
    detail = (
        chat["client"]
        .get(f"/conversations/{done['conversation_id']}", headers=chat["headers"])
        .json()
    )
    assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]


@pytest.mark.parametrize("partial", [False, True])
def test_chat_stream_reports_errors_without_saving(chat, monkeypatch, partial):
    def down(question, mode):
        if partial:
            yield "Partial answer"
        raise AppError("Search unavailable.", code="search_unavailable", status_code=503)

    monkeypatch.setattr(pipeline, "stream", down)
    response = chat["client"].post(
        "/chat",
        json={"mode": "academic", "question": "Hi", "stream": True},
        headers=chat["headers"],
    )

    assert response.status_code == 200
    assert "event: error\n" in response.text
    assert "event: done" not in response.text
    error = json.loads(response.text.strip().split("data: ")[-1])["error"]
    assert error["code"] == "search_unavailable"
    assert error["request_id"] != "-"
    assert chat["client"].get("/conversations", headers=chat["headers"]).json()["total"] == 0


def test_stream_requires_authentication_before_running_pipeline(chat, monkeypatch):
    monkeypatch.setattr(pipeline, "stream", lambda *args: pytest.fail("Unauthenticated call"))
    response = chat["client"].post("/chat", json={"mode": "docs", "question": "Hi", "stream": True})
    assert response.status_code == 401


def test_chat_continues_a_saved_conversation(chat, monkeypatch):
    monkeypatch.setattr(pipeline, "answer", lambda question, mode: EXAMPLE_ANSWERS[mode])
    first = (
        chat["client"]
        .post(
            "/chat",
            json={"mode": "academic", "question": "First question"},
            headers=chat["headers"],
        )
        .json()
    )

    second = chat["client"].post(
        "/chat",
        json={
            "mode": "academic",
            "question": "A follow-up",
            "conversation_id": first["conversation_id"],
        },
        headers=chat["headers"],
    )

    assert second.status_code == 200
    body = second.json()
    assert body["conversation_id"] == first["conversation_id"]
    assert body["conversation_title"] == first["conversation_title"]
    history = chat["client"].get("/conversations", headers=chat["headers"]).json()
    assert history["total"] == 1
    assert history["conversations"][0]["message_count"] == 4

    detail = (
        chat["client"]
        .get(f"/conversations/{first['conversation_id']}", headers=chat["headers"])
        .json()
    )
    assert [message["role"] for message in detail["messages"]] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]


def test_chat_refuses_to_continue_another_students_conversation(chat, monkeypatch):
    monkeypatch.setattr(pipeline, "answer", lambda question, mode: EXAMPLE_ANSWERS[mode])
    saved = (
        chat["client"]
        .post("/chat", json={"mode": "academic", "question": "Private"}, headers=chat["headers"])
        .json()
    )

    response = chat["client"].post(
        "/chat",
        json={
            "mode": "academic",
            "question": "Someone else's follow-up",
            "conversation_id": saved["conversation_id"],
        },
        headers=chat["other_headers"],
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert chat["client"].get("/conversations", headers=chat["other_headers"]).json()["total"] == 0


def test_chat_refuses_a_mode_mismatch(chat, monkeypatch):
    monkeypatch.setattr(pipeline, "answer", lambda question, mode: EXAMPLE_ANSWERS[mode])
    saved = (
        chat["client"]
        .post("/chat", json={"mode": "academic", "question": "Academic"}, headers=chat["headers"])
        .json()
    )

    response = chat["client"].post(
        "/chat",
        json={
            "mode": "docs",
            "question": "Docs follow-up",
            "conversation_id": saved["conversation_id"],
        },
        headers=chat["headers"],
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conversation_mode_mismatch"
    detail = (
        chat["client"]
        .get(f"/conversations/{saved['conversation_id']}", headers=chat["headers"])
        .json()
    )
    assert len(detail["messages"]) == 2


def test_chat_stream_rejects_a_missing_or_foreign_conversation_before_pipeline(chat, monkeypatch):
    monkeypatch.setattr(pipeline, "answer", lambda question, mode: EXAMPLE_ANSWERS[mode])
    monkeypatch.setattr(pipeline, "stream", lambda *args: pytest.fail("Pipeline should not run"))
    saved = (
        chat["client"]
        .post("/chat", json={"mode": "academic", "question": "Private"}, headers=chat["headers"])
        .json()
    )

    for conversation_id, headers, expected in [
        (saved["conversation_id"], chat["other_headers"], 404),
        (999999999, chat["headers"], 404),
    ]:
        response = chat["client"].post(
            "/chat",
            json={
                "mode": "academic",
                "question": "Follow-up",
                "stream": True,
                "conversation_id": conversation_id,
            },
            headers=headers,
        )

        assert response.status_code == expected
        assert response.json()["error"]["code"] == "not_found"


def test_chat_stream_rejects_a_mode_mismatch_before_pipeline(chat, monkeypatch):
    monkeypatch.setattr(pipeline, "answer", lambda question, mode: EXAMPLE_ANSWERS[mode])
    monkeypatch.setattr(pipeline, "stream", lambda *args: pytest.fail("Pipeline should not run"))
    saved = (
        chat["client"]
        .post("/chat", json={"mode": "academic", "question": "Academic"}, headers=chat["headers"])
        .json()
    )

    response = chat["client"].post(
        "/chat",
        json={
            "mode": "docs",
            "question": "Docs follow-up",
            "stream": True,
            "conversation_id": saved["conversation_id"],
        },
        headers=chat["headers"],
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conversation_mode_mismatch"


def test_chat_generates_a_short_title(chat, monkeypatch):
    monkeypatch.setattr(pipeline, "answer", lambda question, mode: EXAMPLE_ANSWERS["docs"])
    question = "How do I request an official transcript for a semester abroad?"

    response = chat["client"].post(
        "/chat", json={"mode": "docs", "question": question}, headers=chat["headers"]
    )

    assert response.status_code == 200
    title = response.json()["conversation_title"]
    assert len(title) <= 61
    assert title.endswith("…")
