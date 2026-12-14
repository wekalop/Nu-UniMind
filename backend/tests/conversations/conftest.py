"""DB-backed fixtures for conversation history tests."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.auth.service import create_access_token
from app.db import models
from app.db.session import get_db
from app.main import create_app


def _headers(student: models.Student) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(student.id)}"}


def _conversation(
    db,
    student: models.Student,
    *,
    title: str,
    mode: str,
    created_at: datetime,
    messages: list[tuple[str, str, datetime, list[dict]]],
) -> models.Conversation:
    conversation = models.Conversation(
        student_id=student.id,
        mode=mode,
        title=title,
        created_at=created_at,
    )
    db.add(conversation)
    db.flush()
    db.add_all(
        models.Message(
            conversation_id=conversation.id,
            role=role,
            content=content,
            sources=sources,
            created_at=created_at_at,
        )
        for role, content, created_at_at, sources in messages
    )
    return conversation


@pytest.fixture
def history(db):
    """Two students with fixed conversations, plus an empty student and a test client."""
    owner = models.Student(name="Owner Student")
    other = models.Student(name="Other Student")
    empty = models.Student(name="Empty Student")
    db.add_all([owner, other, empty])
    db.flush()

    day6 = datetime(2026, 11, 6, 9, 15, tzinfo=UTC)
    day5 = datetime(2026, 11, 5, 14, 30, tzinfo=UTC)
    day4 = datetime(2026, 11, 4, 10, 0, tzinfo=UTC)

    c1 = _conversation(
        db,
        owner,
        title="Can I take Machine Learning next semester?",
        mode="academic",
        created_at=day6,
        messages=[
            ("user", "Can I take Machine Learning next semester?", day6, []),
            (
                "assistant",
                "Yes, if you pass MATH 251 this term.",
                day6 + timedelta(seconds=30),
                [
                    {
                        "title": "Academic Bylaws, Article 14: Prerequisites and credit load",
                        "page": 12,
                        "version": "2023",
                        "excerpt": (
                            "A student may register for a course only if the published "
                            "prerequisites are satisfied."
                        ),
                        "document_id": "bylaws-2023-art14",
                    }
                ],
            ),
        ],
    )
    c2 = _conversation(
        db,
        owner,
        title="How do I request an official transcript?",
        mode="docs",
        created_at=day5,
        messages=[
            ("user", "How do I request an official transcript?", day5, []),
            (
                "assistant",
                "Submit the request form at the registrar and pay the fee.",
                day5 + timedelta(seconds=40),
                [
                    {
                        "title": "Student Procedures: Transcript requests",
                        "page": 3,
                        "version": "Sept 2026",
                        "excerpt": None,
                        "document_id": "procedures-transcripts",
                    }
                ],
            ),
        ],
    )
    c3 = _conversation(
        db,
        owner,
        title="Credit load for the 2026 fall term",
        mode="academic",
        created_at=day4,
        messages=[
            ("user", "How many credits can I register for this term?", day4, []),
            (
                "assistant",
                "The normal load is 15 credits; 18 needs an advisor approval.",
                day4 + timedelta(seconds=20),
                [],
            ),
        ],
    )
    c4 = _conversation(
        db,
        other,
        title="Retake policy for failed courses",
        mode="academic",
        created_at=datetime(2026, 11, 6, 11, 0, tzinfo=UTC),
        messages=[
            ("user", "Can I retake a failed course?", datetime(2026, 11, 6, 11, 0, tzinfo=UTC), []),
            (
                "assistant",
                "Yes. A failed course can be retaken once for grade replacement.",
                datetime(2026, 11, 6, 11, 0, 25, tzinfo=UTC),
                [],
            ),
        ],
    )
    db.commit()

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db

    return {
        "client": TestClient(app),
        "db": db,
        "owner": owner,
        "other": other,
        "empty": empty,
        "headers": _headers(owner),
        "other_headers": _headers(other),
        "empty_headers": _headers(empty),
        "c1": c1,
        "c2": c2,
        "c3": c3,
        "c4": c4,
    }
