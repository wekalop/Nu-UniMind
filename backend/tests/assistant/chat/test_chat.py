import json

import pytest

from app.assistant.chat.service import EXAMPLE_ANSWERS
from app.assistant.rag import pipeline
from app.auth.service import create_access_token
from app.core.errors import AppError

AUTH = {"Authorization": f"Bearer {create_access_token(1)}"}


@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_chat_returns_the_pipeline_answer(client, monkeypatch, mode):
    calls = []
    monkeypatch.setattr(
        pipeline, "answer", lambda question, m: calls.append((question, m)) or EXAMPLE_ANSWERS[m]
    )

    response = client.post("/chat", json={"mode": mode, "question": "Hi"}, headers=AUTH)

    assert response.status_code == 200
    assert calls == [("Hi", mode)]
    assert {"title", "page", "version"} <= set(response.json()["sources"][0])


def test_chat_reports_an_unavailable_pipeline(client, monkeypatch):
    # Stand-in for a pipeline whose LLM is down.
    def down(question, mode):
        raise AppError("The assistant is unavailable.", code="llm_unavailable", status_code=503)

    monkeypatch.setattr(pipeline, "answer", down)

    response = client.post("/chat", json={"mode": "academic", "question": "Hi"}, headers=AUTH)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer not-a-token"}])
def test_chat_requires_valid_token(client, headers):
    response = client.post("/chat", json={"mode": "docs", "question": "Hi"}, headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_chat_rejects_unknown_mode(client):
    response = client.post("/chat", json={"mode": "other", "question": "Hi"}, headers=AUTH)

    assert response.status_code == 422


@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_chat_stream_sends_json_events_then_final_answer(client, monkeypatch, mode):
    def chunks(question, chosen_mode):
        assert (question, chosen_mode) == ("Hi", mode)
        yield 'Hello "student"\nأهلاً'
        yield EXAMPLE_ANSWERS[mode]

    monkeypatch.setattr(pipeline, "stream", chunks)
    response = client.post(
        "/chat", json={"mode": mode, "question": "Hi", "stream": True}, headers=AUTH
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    events = response.text.strip().split("\n\n")
    assert events[0].startswith("event: delta\ndata: ")
    assert json.loads(events[0].split("data: ", 1)[1]) == {"text": 'Hello "student"\nأهلاً'}
    assert events[1].startswith("event: done\ndata: ")
    assert json.loads(events[1].split("data: ", 1)[1]) == EXAMPLE_ANSWERS[mode].model_dump()


@pytest.mark.parametrize("partial", [False, True])
def test_chat_stream_reports_errors_without_a_done_event(client, monkeypatch, partial):
    def down(question, mode):
        if partial:
            yield "Partial answer"
        raise AppError("Search unavailable.", code="search_unavailable", status_code=503)

    monkeypatch.setattr(pipeline, "stream", down)
    response = client.post(
        "/chat", json={"mode": "academic", "question": "Hi", "stream": True}, headers=AUTH
    )

    assert response.status_code == 200
    assert "event: error\n" in response.text
    assert "event: done" not in response.text
    error = json.loads(response.text.strip().split("data: ")[-1])["error"]
    assert error["code"] == "search_unavailable"
    assert error["request_id"] != "-"


def test_stream_requires_authentication_before_running_pipeline(client, monkeypatch):
    monkeypatch.setattr(pipeline, "stream", lambda *args: pytest.fail("Unauthenticated call"))
    response = client.post("/chat", json={"mode": "docs", "question": "Hi", "stream": True})
    assert response.status_code == 401
