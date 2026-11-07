"""Conversation history storage.

`ConversationRepository` is the interface the service depends on. The in-memory
implementation below is a temporary stand-in until the PostgreSQL models and Alembic
migrations land. Replacing it should not change the router, service or schemas.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, Protocol

Mode = Literal["academic", "docs"]
Role = Literal["user", "assistant"]


@dataclass(frozen=True, slots=True)
class SourceRecord:
    """A document passage an assistant answer was based on."""

    title: str
    page: int
    version: str
    excerpt: str | None = None
    document_id: str | None = None


@dataclass(frozen=True, slots=True)
class MessageRecord:
    id: int
    role: Role
    content: str
    created_at: datetime
    sources: tuple[SourceRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class ConversationRecord:
    id: int
    student_id: str
    title: str
    mode: Mode
    created_at: datetime
    messages: tuple[MessageRecord, ...] = ()

    @property
    def updated_at(self) -> datetime:
        """Time of the most recent message, or creation time for an empty conversation."""
        return max((message.created_at for message in self.messages), default=self.created_at)


class ConversationRepository(Protocol):
    """Read access to conversations and their messages."""

    def list_conversations(
        self,
        student_id: str,
        *,
        mode: Mode | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ConversationRecord], int]:
        """Return matching conversations newest first, plus the total before pagination."""

    def get_conversation(self, student_id: str, conversation_id: int) -> ConversationRecord | None:
        """Return the conversation only if it belongs to `student_id`."""


def _utc(day: int, hour: int, minute: int, second: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute, second, tzinfo=UTC)


_SEED_CONVERSATIONS: tuple[ConversationRecord, ...] = (
    ConversationRecord(
        id=101,
        student_id="STU-001",
        title="Can I take Machine Learning next semester?",
        mode="academic",
        created_at=_utc(6, 9, 15),
        messages=(
            MessageRecord(
                id=1001,
                role="user",
                content="Can I take Machine Learning next semester?",
                created_at=_utc(6, 9, 15),
            ),
            MessageRecord(
                id=1002,
                role="assistant",
                content="Yes, if you pass MATH 251 this term.",
                created_at=_utc(6, 9, 15, 30),
                sources=(
                    SourceRecord(
                        title="Academic Bylaws, Article 14: Prerequisites and credit load",
                        page=12,
                        version="2023",
                        excerpt=(
                            "A student may register for a course only if the published "
                            "prerequisites are satisfied."
                        ),
                        document_id="bylaws-2023-art14",
                    ),
                ),
            ),
        ),
    ),
    ConversationRecord(
        id=102,
        student_id="STU-001",
        title="How do I request an official transcript?",
        mode="docs",
        created_at=_utc(5, 14, 30),
        messages=(
            MessageRecord(
                id=1021,
                role="user",
                content="How do I request an official transcript?",
                created_at=_utc(5, 14, 30),
            ),
            MessageRecord(
                id=1022,
                role="assistant",
                content="Submit the request form at the registrar and pay the fee.",
                created_at=_utc(5, 14, 30, 40),
                sources=(
                    SourceRecord(
                        title="Student Procedures: Transcript requests",
                        page=3,
                        version="Sept 2026",
                        document_id="procedures-transcripts",
                    ),
                ),
            ),
        ),
    ),
    ConversationRecord(
        id=103,
        student_id="STU-001",
        title="Credit load for the 2026 fall term",
        mode="academic",
        created_at=_utc(4, 10, 0),
        messages=(
            MessageRecord(
                id=1031,
                role="user",
                content="How many credits can I register for this term?",
                created_at=_utc(4, 10, 0),
            ),
            MessageRecord(
                id=1032,
                role="assistant",
                content="The normal load is 15 credits; 18 needs an advisor approval.",
                created_at=_utc(4, 10, 0, 20),
            ),
        ),
    ),
    ConversationRecord(
        id=201,
        student_id="STU-002",
        title="Retake policy for failed courses",
        mode="academic",
        created_at=_utc(6, 11, 0),
        messages=(
            MessageRecord(
                id=2011,
                role="user",
                content="Can I retake a failed course?",
                created_at=_utc(6, 11, 0),
            ),
            MessageRecord(
                id=2012,
                role="assistant",
                content="Yes. A failed course can be retaken once for grade replacement.",
                created_at=_utc(6, 11, 0, 25),
            ),
        ),
    ),
)


class InMemoryConversationRepository:
    """Fixed dataset for local development and tests."""

    def __init__(self, conversations: tuple[ConversationRecord, ...] = _SEED_CONVERSATIONS) -> None:
        self._conversations = conversations

    def list_conversations(
        self,
        student_id: str,
        *,
        mode: Mode | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ConversationRecord], int]:
        matches = [
            conversation
            for conversation in self._conversations
            if conversation.student_id == student_id and (mode is None or conversation.mode == mode)
        ]
        matches.sort(
            key=lambda conversation: (conversation.updated_at, conversation.id), reverse=True
        )
        return matches[offset : offset + limit], len(matches)

    def get_conversation(self, student_id: str, conversation_id: int) -> ConversationRecord | None:
        for conversation in self._conversations:
            if conversation.id == conversation_id and conversation.student_id == student_id:
                return conversation
        return None
