"""Conversation history test data, written to the test database and rolled back after."""

from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.auth.service import create_access_token
from app.db.models import Conversation, Message, Student, StudentCredential
from app.db.session import get_db
from app.main import create_app


# The client, three students' auth headers, and the ids of the saved conversations.
@dataclass
class History:
    client: TestClient
    student: dict[str, str]
    other: dict[str, str]
    empty: dict[str, str]
    ids: dict[str, int]


# A signed-up student with the given username.
def _student(db, username: str) -> Student:
    student = Student()
    student.credentials = StudentCredential(email=f"{username}@nu.edu.eg", password_hash="x")
    db.add(student)
    return student


# A time on 1 December 2026, so the order of conversations is fixed.
def _at(day: int, hour: int) -> datetime:
    return datetime(2026, 12, day, hour, tzinfo=UTC)


SOURCE = {
    "title": "Academic Bylaws, Article 14: Prerequisites and credit load",
    "page": 12,
    "version": "2023",
    "excerpt": "A student may register for a course once its prerequisites are passed.",
    "document_id": "bylaws-2023-art14",
}


# Student A has three conversations (newest: "ml", then "transcript", then "load");
# student B has one; the third student has none.
@pytest.fixture
def history(db) -> History:
    owner = _student(db, "history.owner0001")
    other = _student(db, "history.other0001")
    empty = _student(db, "history.empty0001")
    db.flush()

    # One conversation with its messages, each (role, content, sources, day, hour).
    def conversation(student, mode, title, created, messages):
        item = Conversation(student_id=student.id, mode=mode, title=title, created_at=created)
        db.add(item)
        db.flush()
        for role, content, sources, day, hour in messages:
            db.add(
                Message(
                    conversation_id=item.id,
                    role=role,
                    content=content,
                    sources=sources,
                    created_at=_at(day, hour),
                )
            )
        return item

    ml = conversation(
        owner,
        "academic",
        "Can I take Machine Learning next semester?",
        _at(1, 9),
        [
            ("user", "Can I take Machine Learning next semester?", [], 5, 9),
            ("assistant", "Yes, if you pass MATH 251 [1].", [SOURCE], 5, 10),
        ],
    )
    transcript = conversation(
        owner,
        "docs",
        "How do I request an official transcript?",
        _at(1, 8),
        [("user", "How do I request an official transcript?", [], 4, 9)],
    )
    load = conversation(owner, "academic", "Credit load", _at(1, 7), [])
    theirs = conversation(
        other, "academic", "Retake policy", _at(1, 6), [("user", "Retake?", [], 2, 9)]
    )
    db.commit()

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db

    # Auth headers for one student.
    def auth(student):
        return {"Authorization": f"Bearer {create_access_token(student.id)}"}

    return History(
        client=TestClient(app),
        student=auth(owner),
        other=auth(other),
        empty=auth(empty),
        ids={"ml": ml.id, "transcript": transcript.id, "load": load.id, "theirs": theirs.id},
    )
