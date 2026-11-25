"""Conversation history business logic: ownership, ordering and response shaping."""

from app.conversations.repository import ConversationRecord, ConversationRepository, Mode
from app.conversations.schemas import ConversationList, ConversationSummary


def _to_summary(conversation: ConversationRecord) -> ConversationSummary:
    return ConversationSummary(
        id=conversation.id,
        title=conversation.title,
        mode=conversation.mode,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=len(conversation.messages),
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
