import json
from dataclasses import dataclass
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.assistant.chat import service
from app.assistant.chat.service import EXAMPLE_ANSWERS
from app.assistant.rag import pipeline
from app.assistant.rag.schemas import Turn
from app.auth.service import create_access_token
from app.conversations.service import title_from_question
from app.core.errors import AppError
from app.db import student_repository
from app.db.models import (
    Conversation,
    Course,
    Enrollment,
    Message,
    Student,
    StudentCredential,
)
from app.db.session import get_db
from app.main import create_app

AUTH = {"Authorization": f"Bearer {create_access_token(1)}"}


# Keep chat tests offline; title generation is covered in the conversations tests.
@pytest.fixture(autouse=True)
def fallback_titles(monkeypatch):
    monkeypatch.setattr(service, "generate_title", title_from_question)


# A signed-in student on the test database: the client, their headers and their row.
@dataclass
class Chat:
    client: TestClient
    headers: dict[str, str]
    student: Student


# A new student with no record, with the API reading and writing the test transaction.
@pytest.fixture
def chat(db) -> Chat:
    student = Student()
    student.credentials = StudentCredential(email="chat.test0001@nu.edu.eg", password_hash="x")
    db.add(student)
    db.commit()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    headers = {"Authorization": f"Bearer {create_access_token(student.id)}"}
    return Chat(TestClient(app), headers, student)


# The pipeline replaced by one that returns the example answer and records its calls.
@pytest.fixture
def answers(monkeypatch):
    calls = []

    # Record the call and return the example answer for the mode.
    def fake(question, mode, student=pipeline.NO_RECORD, history=()):
        calls.append((question, mode, student, list(history)))
        return EXAMPLE_ANSWERS[mode]

    monkeypatch.setattr(pipeline, "answer", fake)
    return calls


# The student's conversations with their messages, as (mode, title, [(role, content)]).
def saved(db, student):
    conversations = db.scalars(
        select(Conversation).where(Conversation.student_id == student.id).order_by(Conversation.id)
    ).all()
    return [
        (
            c.mode,
            c.title,
            [
                (m.role, m.content)
                for m in db.scalars(
                    select(Message).where(Message.conversation_id == c.id).order_by(Message.id)
                )
            ],
        )
        for c in conversations
    ]


# Chat returns the pipeline answer.
@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_chat_returns_the_pipeline_answer(chat, answers, mode):
    response = chat.client.post(
        "/chat", json={"mode": mode, "question": "Hi"}, headers=chat.headers
    )

    assert response.status_code == 200
    assert [(q, m) for q, m, _, _ in answers] == [("Hi", mode)]
    assert {"title", "page", "version"} <= set(response.json()["sources"][0])


# Chat reports an unavailable pipeline.
def test_chat_reports_an_unavailable_pipeline(chat, monkeypatch, db):
    # Stand-in for a pipeline whose LLM is down.
    def down(*args, **kwargs):
        raise AppError("The assistant is unavailable.", code="llm_unavailable", status_code=503)

    monkeypatch.setattr(pipeline, "answer", down)

    response = chat.client.post(
        "/chat", json={"mode": "academic", "question": "Hi"}, headers=chat.headers
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"
    assert saved(db, chat.student) == []


# Chat requires valid token.
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer not-a-token"}])
def test_chat_requires_valid_token(client, headers):
    response = client.post("/chat", json={"mode": "docs", "question": "Hi"}, headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# Chat rejects unknown mode.
def test_chat_rejects_unknown_mode(client):
    response = client.post("/chat", json={"mode": "other", "question": "Hi"}, headers=AUTH)

    assert response.status_code == 422


# Chat stream sends json events then final answer.
@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_chat_stream_sends_json_events_then_final_answer(chat, monkeypatch, mode):
    # The streamed text, then the final answer.
    def chunks(question, chosen_mode, student, history=()):
        assert (question, chosen_mode) == ("Hi", mode)
        yield 'Hello "student"\nأهلاً'
        yield EXAMPLE_ANSWERS[mode]

    monkeypatch.setattr(pipeline, "stream", chunks)
    response = chat.client.post(
        "/chat", json={"mode": mode, "question": "Hi", "stream": True}, headers=chat.headers
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    events = response.text.strip().split("\n\n")
    assert events[0].startswith("event: delta\ndata: ")
    assert json.loads(events[0].split("data: ", 1)[1]) == {"text": 'Hello "student"\nأهلاً'}
    assert events[1].startswith("event: done\ndata: ")
    done = json.loads(events[1].split("data: ", 1)[1])
    assert done["conversation_id"] is not None
    assert {**done, "conversation_id": None} == EXAMPLE_ANSWERS[mode].model_dump()


# Chat stream reports errors without a done event.
@pytest.mark.parametrize("partial", [False, True])
def test_chat_stream_reports_errors_without_a_done_event(chat, monkeypatch, db, partial):
    # A stream that fails, after some text when `partial`.
    def down(question, mode, student, history=()):
        if partial:
            yield "Partial answer"
        raise AppError("Search unavailable.", code="search_unavailable", status_code=503)

    monkeypatch.setattr(pipeline, "stream", down)
    response = chat.client.post(
        "/chat", json={"mode": "academic", "question": "Hi", "stream": True}, headers=chat.headers
    )

    assert response.status_code == 200
    assert "event: error\n" in response.text
    assert "event: done" not in response.text
    error = json.loads(response.text.strip().split("data: ")[-1])["error"]
    assert error["code"] == "search_unavailable"
    assert error["request_id"] != "-"
    assert saved(db, chat.student) == []


# Stream requires authentication before running pipeline.
def test_stream_requires_authentication_before_running_pipeline(client, monkeypatch):
    monkeypatch.setattr(
        pipeline, "stream", lambda *args, **kwargs: pytest.fail("Unauthenticated call")
    )
    response = client.post("/chat", json={"mode": "docs", "question": "Hi", "stream": True})
    assert response.status_code == 401


# A first question starts a conversation titled from it, with both messages saved.
def test_chat_saves_a_new_conversation(chat, answers, db):
    response = chat.client.post(
        "/chat", json={"mode": "academic", "question": "Can I take ML?"}, headers=chat.headers
    )

    body = response.json()
    assert body["conversation_id"] is not None
    assert saved(db, chat.student) == [
        (
            "academic",
            "Can I take ML?",
            [("user", "Can I take ML?"), ("assistant", EXAMPLE_ANSWERS["academic"].answer)],
        )
    ]
    message = db.scalars(select(Message).where(Message.role == "assistant")).all()[-1]
    assert message.sources[0]["title"] == "Mock bylaw"


# A new conversation stores the compact title generated from its first question.
def test_chat_saves_the_generated_conversation_title(chat, answers, monkeypatch, db):
    monkeypatch.setattr(service, "generate_title", lambda question: "Machine Learning eligibility")

    response = chat.client.post(
        "/chat", json={"mode": "academic", "question": "Can I take ML?"}, headers=chat.headers
    )

    assert response.status_code == 200
    [(_, title, _)] = saved(db, chat.student)
    assert title == "Machine Learning eligibility"


# Sending the conversation id adds the next question to the same conversation.
def test_chat_continues_a_conversation(chat, answers, db):
    first = chat.client.post(
        "/chat", json={"mode": "docs", "question": "Transcript?"}, headers=chat.headers
    ).json()

    second = chat.client.post(
        "/chat",
        json={"mode": "docs", "question": "How long?", "conversation_id": first["conversation_id"]},
        headers=chat.headers,
    ).json()

    assert second["conversation_id"] == first["conversation_id"]
    [(_, _, messages)] = saved(db, chat.student)
    assert [content for role, content in messages if role == "user"] == ["Transcript?", "How long?"]


# A saved chat shows in the history list and opens with its sources.
def test_saved_chat_shows_in_history(chat, answers):
    body = chat.client.post(
        "/chat", json={"mode": "academic", "question": "Can I?"}, headers=chat.headers
    ).json()

    listing = chat.client.get("/conversations", headers=chat.headers).json()
    detail = chat.client.get(
        f"/conversations/{body['conversation_id']}", headers=chat.headers
    ).json()

    assert [c["title"] for c in listing["conversations"]] == ["Can I?"]
    assert detail["messages"][1]["sources"][0]["title"] == "Mock bylaw"


# Another student's conversation id is refused before the pipeline runs.
def test_chat_refuses_another_students_conversation(chat, answers, db):
    other = Student()
    other.credentials = StudentCredential(email="chat.other0001@nu.edu.eg", password_hash="x")
    db.add(other)
    db.flush()
    theirs = Conversation(student_id=other.id, mode="academic", title="Theirs")
    db.add(theirs)
    db.commit()

    response = chat.client.post(
        "/chat",
        json={"mode": "academic", "question": "Hi", "conversation_id": theirs.id},
        headers=chat.headers,
    )

    assert response.status_code == 404
    assert answers == []


# A conversation keeps one assistant; continuing it in the other mode is refused.
def test_chat_refuses_a_conversation_of_the_other_assistant(chat, answers):
    first = chat.client.post(
        "/chat", json={"mode": "docs", "question": "Transcript?"}, headers=chat.headers
    ).json()

    response = chat.client.post(
        "/chat",
        json={"mode": "academic", "question": "Hi", "conversation_id": first["conversation_id"]},
        headers=chat.headers,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "conversation_mode_mismatch"


# A streamed answer is saved once it is complete, and the done event carries its id.
def test_streamed_chat_is_saved_when_done(chat, monkeypatch, db):
    monkeypatch.setattr(
        pipeline, "stream", lambda *args, **kwargs: iter(["Yes", EXAMPLE_ANSWERS["academic"]])
    )

    response = chat.client.post(
        "/chat",
        json={"mode": "academic", "question": "Can I?", "stream": True},
        headers=chat.headers,
    )

    done = json.loads(response.text.strip().split("data: ")[-1])
    [(mode, title, messages)] = saved(db, chat.student)
    assert done["conversation_id"] is not None
    assert (mode, title, [role for role, _ in messages]) == (
        "academic",
        "Can I?",
        ["user", "assistant"],
    )


@pytest.mark.parametrize("stream", [False, True])
def test_graduation_credits_use_the_saved_record(chat, catalog, monkeypatch, db, stream):
    def unexpected_pipeline(*args, **kwargs):
        pytest.fail("Graduation credit totals should come from the audit")

    monkeypatch.setattr(pipeline, "answer", unexpected_pipeline)
    monkeypatch.setattr(pipeline, "stream", unexpected_pipeline)
    catalog["program"].total_credits = 136
    chat.student.curriculum_id = catalog["curriculum"].id
    chat.student.record_source = "self"
    for code, status, grade in [("TST 101", "completed", "B"), ("TST 102", "in_progress", None)]:
        course = db.scalar(select(Course).where(Course.code == code))
        db.add(
            Enrollment(
                student_id=chat.student.id,
                course_id=course.id,
                term="Fall 2024",
                status=status,
                grade=grade,
            )
        )
    db.commit()

    response = chat.client.post(
        "/chat",
        json={
            "mode": "academic",
            "question": "how many credit hours i still have to graduate",
            "stream": stream,
        },
        headers=chat.headers,
    )

    assert response.status_code == 200
    result = (
        json.loads(response.text.split("event: done\ndata: ")[1]) if stream else response.json()
    )
    assert "requires 136 credit hours" in result["answer"]
    assert "earned 3 toward graduation, with 133 remaining" in result["answer"]
    assert "3 credit hours in progress" in result["answer"]
    assert result["suggestions"][0]["target"] == "/academics"
    assert saved(db, chat.student)[0][2][-1] == ("assistant", result["answer"])


@pytest.mark.parametrize(
    "question",
    ["How many credits is the graduation project?", "مشروع التخرج كام ساعة؟"],
)
def test_graduation_project_question_does_not_use_degree_totals(question, monkeypatch):
    def unexpected_audit(*args):
        pytest.fail("Project credit questions belong to the usual pipeline")

    monkeypatch.setattr(service, "get_audit", unexpected_audit)
    request = service.ChatRequest(mode="academic", question=question)
    assert service._graduation_credit_answer(None, "1", request) is None


# Academic mode passes the student's record; Docs mode never reads it.
def test_academic_mode_uses_the_students_record(chat, answers, catalog, monkeypatch, db):
    monkeypatch.setitem(student_repository._PROGRAM_CODES, "BSc Testing", "bsc-test")
    tst101 = db.scalar(select(Course).where(Course.code == "TST 101"))
    tst102 = db.scalar(select(Course).where(Course.code == "TST 102"))
    chat.student.curriculum_id = catalog["curriculum"].id
    chat.student.record_source = "sample"
    db.add_all(
        [
            Enrollment(
                student_id=chat.student.id,
                course_id=tst101.id,
                term="Fall 2024",
                status="completed",
                grade="B+",
            ),
            Enrollment(
                student_id=chat.student.id,
                course_id=tst102.id,
                term="Spring 2025",
                status="in_progress",
            ),
        ]
    )
    db.commit()

    chat.client.post("/chat", json={"mode": "academic", "question": "Q"}, headers=chat.headers)
    chat.client.post("/chat", json={"mode": "docs", "question": "Q"}, headers=chat.headers)

    academic, docs = answers[0][2], answers[1][2]
    assert academic.scope == {"program": "bsc-test", "curriculum_version": "2024"}
    assert academic.has_record
    assert academic.description == (
        "BSc Testing student, 2024 curriculum (Sample record). Courses: "
        "TST 101 Testing I (B+, Fall 2024); TST 102 Testing II (in progress, Spring 2025)"
    )
    assert "Cumulative GPA: 3.30 over 3 graded credits" in academic.record
    assert "Credits: 3 earned of" in academic.record
    assert "Registration limit at this GPA: 18 credits" in academic.record
    assert "TST 101 Testing I (3 cr, B+, Fall 2024)" in academic.record
    assert "  TST: passed: TST 101 Testing I. in progress: TST 102 Testing II" in academic.record
    assert "sample record" in academic.record
    assert chat.student.credentials.email not in academic.record
    assert docs is pipeline.NO_RECORD


# A student who skipped onboarding gets the default scope and no "met / missing" checks.
@pytest.mark.parametrize(
    ("program", "older_version"),
    [("bsc-ai", "2019"), ("bsc-bi", "2018"), ("bsc-cs", "2017")],
)
@pytest.mark.parametrize(
    ("student_no", "source", "expected"),
    [
        ("230000000", "self", "old"),
        ("240000000", "self", "old"),
        ("250000000", "self", "22-23"),
        ("260000000", "self", "22-23"),
        ("250000000", "sample", "saved"),
        (None, "self", "saved"),
    ],
)
def test_academic_scope_uses_program_and_cohort(
    monkeypatch, program, older_version, student_no, source, expected
):
    data = {
        "program": "Test program",
        "program_code": program,
        "curriculum_version": "saved",
        "courses": [],
    }
    monkeypatch.setattr(
        service.StudentRepository, "getStudentData", lambda student_id, session: data
    )
    student = SimpleNamespace(student_no=student_no, record_source=source)
    db = SimpleNamespace(get=lambda model, student_id: student)

    context = service.student_context(db, "1")

    version = older_version if expected == "old" else expected
    assert context.scope == {"program": program, "curriculum_version": version}
    assert f"{version} curriculum" in context.description


def test_student_without_a_record_gets_the_default_context(chat, db):
    assert service.student_context(db, str(chat.student.id)) is pipeline.NO_RECORD


# A program whose bylaws are not loaded yet falls back to the default scope.
def test_program_without_bylaws_gets_the_default_context(chat, catalog, db):
    chat.student.curriculum_id = catalog["curriculum"].id
    db.commit()

    assert service.student_context(db, str(chat.student.id)) is pipeline.NO_RECORD


# A follow-up gets the recent messages of its conversation; a new chat gets none.
def test_follow_up_gets_the_recent_messages(chat, answers):
    first = chat.client.post(
        "/chat", json={"mode": "docs", "question": "Transcript?"}, headers=chat.headers
    ).json()

    chat.client.post(
        "/chat",
        json={"mode": "docs", "question": "How long?", "conversation_id": first["conversation_id"]},
        headers=chat.headers,
    )

    assert answers[0][3] == []
    assert answers[1][3] == [
        Turn(role="user", content="Transcript?"),
        Turn(role="assistant", content=EXAMPLE_ANSWERS["docs"].answer),
    ]


# Only the last messages are sent: about three question and answer pairs.
def test_follow_up_history_is_limited(chat, answers):
    body = {"mode": "docs", "question": "Q1"}
    conversation_id = chat.client.post("/chat", json=body, headers=chat.headers).json()[
        "conversation_id"
    ]
    for number in range(2, 6):
        body = {"mode": "docs", "question": f"Q{number}", "conversation_id": conversation_id}
        chat.client.post("/chat", json=body, headers=chat.headers)

    history = answers[-1][3]
    assert len(history) == service.HISTORY_MESSAGES
    assert [turn.content for turn in history if turn.role == "user"] == ["Q2", "Q3", "Q4"]


# The streamed answer gets the recent messages too.
def test_streamed_follow_up_gets_the_recent_messages(chat, answers, monkeypatch):
    first = chat.client.post(
        "/chat", json={"mode": "docs", "question": "Transcript?"}, headers=chat.headers
    ).json()
    seen = []

    # Remember the history, then finish with the example answer.
    def chunks(question, mode, student, history=()):
        seen.append(list(history))
        yield EXAMPLE_ANSWERS[mode]

    monkeypatch.setattr(pipeline, "stream", chunks)
    chat.client.post(
        "/chat",
        json={
            "mode": "docs",
            "question": "How long?",
            "stream": True,
            "conversation_id": first["conversation_id"],
        },
        headers=chat.headers,
    )

    assert [turn.content for turn in seen[0]] == ["Transcript?", EXAMPLE_ANSWERS["docs"].answer]
