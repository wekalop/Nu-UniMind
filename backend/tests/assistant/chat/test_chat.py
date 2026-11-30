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
