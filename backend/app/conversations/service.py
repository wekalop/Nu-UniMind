"""Conversation history logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from sqlalchemy.orm import Session

from app.conversations.schemas import (
    ConversationDetail,
    ConversationList,
    ConversationSummary,
    Mode,
)
from app.db.conversation_repository import ConversationRepository

# A sidebar title is one line, so long first questions are cut at a word boundary.
TITLE_MAX_LENGTH = 60
DEFAULT_TITLE = "New chat"


def title_from_question(question: str) -> str:
    """Build a short title from the student's first question.

    Whitespace is collapsed, and a long question is cut at a word boundary. `POST /chat`
    uses this when it starts saving conversations; renaming replaces the result.
    """
    title = " ".join(question.split())
    if not title:
        return DEFAULT_TITLE
    if len(title) <= TITLE_MAX_LENGTH:
        return title

    shortened = title[: TITLE_MAX_LENGTH + 1]
    shortened = shortened.rsplit(" ", 1)[0] if " " in shortened else title[:TITLE_MAX_LENGTH]
    return f"{shortened.rstrip(' ,.;:')}…"


# GET /conversations: the student's own conversations, newest first.
def list_conversations(
    db: Session,
    student_id: str,
    *,
    mode: Mode | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ConversationList:
    data = ConversationRepository.list_conversations(
        student_id,
        mode=mode,
        limit=limit,
        offset=offset,
        session=db,
    )
    return ConversationList(
        conversations=[
            ConversationSummary(**conversation) for conversation in data["conversations"]
        ],
        total=data["total"],
    )


# GET /conversations/{id}: one conversation with its messages and sources.
def get_conversation(db: Session, student_id: str, conversation_id: int) -> ConversationDetail:
    data = ConversationRepository.get_conversation(
        student_id,
        conversation_id,
        session=db,
    )
    return ConversationDetail(**data)


# PATCH /conversations/{id}: replace a title without changing the last-message time.
def rename_conversation(
    db: Session, student_id: str, conversation_id: int, title: str
) -> ConversationSummary:
    data = ConversationRepository.rename_conversation(
        student_id,
        conversation_id,
        title,
        session=db,
    )
    db.commit()
    return ConversationSummary(**data)


# DELETE /conversations/{id}: remove the conversation and its messages.
def delete_conversation(db: Session, student_id: str, conversation_id: int) -> None:
    ConversationRepository.delete_conversation(
        student_id,
        conversation_id,
        session=db,
    )
    db.commit()
