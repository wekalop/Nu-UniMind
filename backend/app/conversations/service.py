"""Conversation history logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
Reads and writes go through `ConversationRepository` (PostgreSQL).
"""

from typing import Any

from sqlalchemy.orm import Session

from app.conversations.schemas import (
    ConversationDetail,
    ConversationList,
    ConversationSummary,
    Message,
    Mode,
    Source,
)
from app.db.conversation_repository import ConversationRepository

# A sidebar title is one line, so long first questions are cut at a word boundary.
TITLE_MAX_LENGTH = 60
DEFAULT_TITLE = "New chat"


# A sidebar title from the first question.
def title_from_question(question: str) -> str:
    """Build a short title from the student's first question.

    Whitespace is collapsed, and a long question is cut at a word boundary. `POST /chat`
    uses this for a new conversation; renaming replaces the result.
    """
    title = " ".join(question.split())
    if not title:
        return DEFAULT_TITLE
    if len(title) <= TITLE_MAX_LENGTH:
        return title

    shortened = title[: TITLE_MAX_LENGTH + 1]
    shortened = shortened.rsplit(" ", 1)[0] if " " in shortened else title[:TITLE_MAX_LENGTH]
    return f"{shortened.rstrip(' ,.;:')}…"


# Saved sources that no longer match the Source shape are skipped instead of failing the page.
def _sources(saved: list[dict[str, Any]]) -> list[Source]:
    sources = []
    for item in saved:
        try:
            sources.append(Source.model_validate(item))
        except ValueError:
            continue
    return sources


# A stored message as the API returns it.
def _message(data: dict[str, Any]) -> Message:
    return Message(
        id=data["id"],
        role=data["role"],
        content=data["content"],
        sources=_sources(data["sources"]),
        created_at=data["created_at"],
    )


# The signed-in student's conversations, newest first.
def list_conversations(
    db: Session,
    student_id: str,
    *,
    mode: Mode | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ConversationList:
    data = ConversationRepository.list_conversations(
        student_id, mode=mode, limit=limit, offset=offset, session=db
    )
    return ConversationList(
        conversations=[ConversationSummary(**row) for row in data["conversations"]],
        total=data["total"],
    )


# One of the student's conversations with its messages. Another student's id is a 404.
def get_conversation(db: Session, student_id: str, conversation_id: int) -> ConversationDetail:
    data = ConversationRepository.get_conversation(student_id, conversation_id, session=db)
    return ConversationDetail(
        id=data["id"],
        title=data["title"],
        mode=data["mode"],
        created_at=data["created_at"],
        updated_at=data["updated_at"],
        messages=[_message(message) for message in data["messages"]],
    )


# PATCH: rename a conversation.
def rename_conversation(
    db: Session, student_id: str, conversation_id: int, title: str
) -> ConversationSummary:
    """Replace one conversation's title. The updated time stays the last message time."""
    row = ConversationRepository.rename_conversation(student_id, conversation_id, title, session=db)
    db.commit()
    return ConversationSummary(**row)


# DELETE: remove a conversation and its messages.
def delete_conversation(db: Session, student_id: str, conversation_id: int) -> None:
    """Delete one conversation; its messages go with it."""
    ConversationRepository.delete_conversation(student_id, conversation_id, session=db)
    db.commit()
