"""Conversation history logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
Mock: fixed data until the PostgreSQL conversation repository lands.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from app.conversations.schemas import (
    ConversationDetail,
    ConversationList,
    ConversationSummary,
    Message,
    Mode,
    Role,
    Source,
)
from app.core.errors import NotFoundError


@dataclass(frozen=True, slots=True)
class _SourceRecord:
    """A document passage an assistant answer was based on."""

    title: str
    page: int
    version: str
    excerpt: str | None = None
    document_id: str | None = None


@dataclass(frozen=True, slots=True)
class _MessageRecord:
    id: int
    role: Role
    content: str
    created_at: datetime
    sources: tuple[_SourceRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class _ConversationRecord:
    id: int
    student_id: str
    title: str
    mode: Mode
    created_at: datetime
    messages: tuple[_MessageRecord, ...] = ()

    @property
    def updated_at(self) -> datetime:
        """Time of the most recent message, or creation time for an empty conversation."""
        return max((message.created_at for message in self.messages), default=self.created_at)


def _utc(day: int, hour: int, minute: int, second: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute, second, tzinfo=UTC)


_CONVERSATIONS: tuple[_ConversationRecord, ...] = (
    _ConversationRecord(
        id=101,
        student_id="STU-001",
        title="Can I take Machine Learning next semester?",
        mode="academic",
        created_at=_utc(6, 9, 15),
        messages=(
            _MessageRecord(
                id=1001,
                role="user",
                content="Can I take Machine Learning next semester?",
                created_at=_utc(6, 9, 15),
            ),
            _MessageRecord(
                id=1002,
                role="assistant",
                content="Yes, if you pass MATH 251 this term.",
                created_at=_utc(6, 9, 15, 30),
                sources=(
                    _SourceRecord(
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
    _ConversationRecord(
        id=102,
        student_id="STU-001",
        title="How do I request an official transcript?",
        mode="docs",
        created_at=_utc(5, 14, 30),
        messages=(
            _MessageRecord(
                id=1021,
                role="user",
                content="How do I request an official transcript?",
                created_at=_utc(5, 14, 30),
            ),
            _MessageRecord(
                id=1022,
                role="assistant",
                content="Submit the request form at the registrar and pay the fee.",
                created_at=_utc(5, 14, 30, 40),
                sources=(
                    _SourceRecord(
                        title="Student Procedures: Transcript requests",
                        page=3,
                        version="Sept 2026",
                        document_id="procedures-transcripts",
                    ),
                ),
            ),
        ),
    ),
    _ConversationRecord(
        id=103,
        student_id="STU-001",
        title="Credit load for the 2026 fall term",
        mode="academic",
        created_at=_utc(4, 10, 0),
        messages=(
            _MessageRecord(
                id=1031,
                role="user",
                content="How many credits can I register for this term?",
                created_at=_utc(4, 10, 0),
            ),
            _MessageRecord(
                id=1032,
                role="assistant",
                content="The normal load is 15 credits; 18 needs an advisor approval.",
                created_at=_utc(4, 10, 0, 20),
            ),
        ),
    ),
    _ConversationRecord(
        id=201,
        student_id="STU-002",
        title="Retake policy for failed courses",
        mode="academic",
        created_at=_utc(6, 11, 0),
        messages=(
            _MessageRecord(
                id=2011,
                role="user",
                content="Can I retake a failed course?",
                created_at=_utc(6, 11, 0),
            ),
            _MessageRecord(
                id=2012,
                role="assistant",
                content="Yes. A failed course can be retaken once for grade replacement.",
                created_at=_utc(6, 11, 0, 25),
            ),
        ),
    ),
)


def _to_source(source: _SourceRecord) -> Source:
    return Source(
        title=source.title,
        page=source.page,
        version=source.version,
        excerpt=source.excerpt,
        document_id=source.document_id,
    )


def _to_message(message: _MessageRecord) -> Message:
    return Message(
        id=message.id,
        role=message.role,
        content=message.content,
        sources=[_to_source(source) for source in message.sources],
        created_at=message.created_at,
    )


def _to_summary(conversation: _ConversationRecord) -> ConversationSummary:
    return ConversationSummary(
        id=conversation.id,
        title=conversation.title,
        mode=conversation.mode,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=len(conversation.messages),
    )


def _to_detail(conversation: _ConversationRecord) -> ConversationDetail:
    return ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        mode=conversation.mode,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        messages=[_to_message(message) for message in conversation.messages],
    )


def list_conversations(
    student_id: str,
    *,
    mode: Mode | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ConversationList:
    matches = [
        conversation
        for conversation in _CONVERSATIONS
        if conversation.student_id == student_id and (mode is None or conversation.mode == mode)
    ]
    matches.sort(key=lambda conversation: (conversation.updated_at, conversation.id), reverse=True)
    page = matches[offset : offset + limit]
    return ConversationList(
        conversations=[_to_summary(conversation) for conversation in page],
        total=len(matches),
    )


def get_conversation(student_id: str, conversation_id: int) -> ConversationDetail:
    for conversation in _CONVERSATIONS:
        if conversation.id == conversation_id and conversation.student_id == student_id:
            return _to_detail(conversation)
    # Also used when the conversation exists but belongs to another student, so the
    # API does not reveal that the id is valid.
    raise NotFoundError("Conversation not found")
