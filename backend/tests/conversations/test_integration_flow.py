"""Final integration check (subtask 10): login, chat and history together."""

import json

import pytest
from fastapi.testclient import TestClient

from app.assistant.chat.service import EXAMPLE_ANSWERS
from app.assistant.rag import pipeline
from app.auth.service import hash_password
from app.conversations import service as conversations_service
from app.db.models import Student, StudentCredential
from app.db.session import get_db
from app.main import create_app

EMAIL = "integration.history0001@nu.edu.eg"
PASSWORD = "Long-enough-1"


# A signed-in student plus the API on the test transaction.
@pytest.fixture
def api(db):
    student = Student()
    student.credentials = StudentCredential(email=EMAIL, password_hash=hash_password(PASSWORD))
    db.add(student)
    db.commit()

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


# Replace the RAG pipeline with the example docs answer and record the follow-up history.
@pytest.fixture
def answers(monkeypatch):
    calls = []

    def fake_answer(question, mode, student=pipeline.NO_RECORD, history=()):
        calls.append((question, mode, list(history)))
        return EXAMPLE_ANSWERS[mode]

    def fake_stream(question, mode, student=pipeline.NO_RECORD, history=()):
        calls.append((question, mode, list(history)))
        yield "Mock stream"
        yield EXAMPLE_ANSWERS[mode]

    monkeypatch.setattr(pipeline, "answer", fake_answer)
    monkeypatch.setattr(pipeline, "stream", fake_stream)
    monkeypatch.setattr(
        conversations_service.llm,
        "generate",
        lambda system, prompt: "Official transcript request",
    )
    return calls


# Send one chat question in either the JSON or streamed response mode.
def _chat(api, headers, question, *, stream, conversation_id=None):
    body = {"mode": "docs", "question": question, "stream": stream}
    if conversation_id is not None:
        body["conversation_id"] = conversation_id
    response = api.post("/chat", json=body, headers=headers)
    assert response.status_code == 200
    if stream:
        done = response.text.strip().split("\n\n")[-1]
        assert done.startswith("event: done\ndata: ")
        return json.loads(done.split("data: ", 1)[1])
    return response.json()


# Sign in, ask and continue a question, then read and manage the saved history.
@pytest.mark.parametrize("stream", [False, True])
def test_login_chat_and_history_work_together(api, answers, stream):
    login = api.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    empty = api.get("/conversations", headers=headers)
    assert empty.status_code == 200
    assert empty.json() == {"conversations": [], "total": 0}

    question = "How do I request an official transcript?"
    first = _chat(api, headers, question, stream=stream)
    conversation_id = first["conversation_id"]
    assert conversation_id is not None
    assert first["answer"] == EXAMPLE_ANSWERS["docs"].answer

    listing = api.get("/conversations", headers=headers).json()
    assert listing["total"] == 1
    row = listing["conversations"][0]
    assert row["id"] == conversation_id
    assert row["title"] == "Official transcript request"
    assert row["mode"] == "docs"
    assert row["message_count"] == 2

    detail = api.get(f"/conversations/{conversation_id}", headers=headers).json()
    assert detail["title"] == "Official transcript request"
    assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][0]["content"] == question
    assert detail["messages"][1]["content"] == EXAMPLE_ANSWERS["docs"].answer
    source = detail["messages"][1]["sources"][0]
    assert (source["title"], source["page"], source["version"]) == (
        "Mock procedure guide",
        1,
        "2023",
    )

    follow_up = _chat(
        api, headers, "How long does it take?", stream=stream, conversation_id=conversation_id
    )
    assert follow_up["conversation_id"] == conversation_id
    assert [turn.content for turn in answers[1][2]] == [
        question,
        EXAMPLE_ANSWERS["docs"].answer,
    ]
    updated = api.get("/conversations", headers=headers).json()
    assert updated["total"] == 1
    assert updated["conversations"][0]["message_count"] == 4
    detail = api.get(f"/conversations/{conversation_id}", headers=headers).json()
    assert [message["role"] for message in detail["messages"]] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]

    renamed = api.patch(
        f"/conversations/{conversation_id}",
        json={"title": "Official transcript steps"},
        headers=headers,
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Official transcript steps"

    deleted = api.delete(f"/conversations/{conversation_id}", headers=headers)
    assert deleted.status_code == 204
    assert api.get("/conversations", headers=headers).json()["total"] == 0
    assert api.get(f"/conversations/{conversation_id}", headers=headers).status_code == 404
