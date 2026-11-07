"""Conversation history business logic: ownership, ordering and response shaping."""

from app.conversations.repository import (
    ConversationRecord,
    ConversationRepository,
    MessageRecord,
    Mode,
    SourceRecord,
)
from app.conversations.schemas import (
    ConversationDetail,
    ConversationList,
    ConversationSummary,
    Message,
    Source,
)
from app.core.errors import NotFoundError


def _to_source(source: SourceRecord) -> Source:
    return Source(
        title=source.title,
        page=source.page,
        version=source.version,
        excerpt=source.excerpt,
        document_id=source.document_id,
    )


def _to_message(message: MessageRecord) -> Message:
    return Message(
        id=message.id,
        role=message.role,
        content=message.content,
        sources=[_to_source(source) for source in message.sources],
        created_at=message.created_at,
    )


def _to_summary(conversation: ConversationRecord) -> ConversationSummary:
    return ConversationSummary(
        id=conversation.id,
        title=conversation.title,
        mode=conversation.mode,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=len(conversation.messages),
    )


def _to_detail(conversation: ConversationRecord) -> ConversationDetail:
    return ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        mode=conversation.mode,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        messages=[_to_message(message) for message in conversation.messages],
    )


def list_conversations(
    repository: ConversationRepository,
    *,
    student_id: str,
    mode: Mode | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ConversationList:
    conversations, total = repository.list_conversations(
        student_id, mode=mode, limit=limit, offset=offset
    )
    return ConversationList(
        conversations=[_to_summary(conversation) for conversation in conversations],
        total=total,
    )


def get_conversation(
    repository: ConversationRepository,
    *,
    student_id: str,
    conversation_id: int,
) -> ConversationDetail:
    conversation = repository.get_conversation(student_id, conversation_id)
    if conversation is None:
        # Also used when the conversation exists but belongs to another student, so the
        # API does not reveal that the id is valid.
        raise NotFoundError("Conversation not found")
    return _to_detail(conversation)
