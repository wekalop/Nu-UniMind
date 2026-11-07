"""HTTP endpoints for conversation history. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.conversations import service
from app.conversations.dependencies import (
    get_conversation_repository,
    get_current_student_id,
)
from app.conversations.repository import ConversationRepository
from app.conversations.schemas import ConversationDetail, ConversationList, Mode

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=ConversationList)
def list_conversations(
    student_id: Annotated[str, Depends(get_current_student_id)],
    repository: Annotated[ConversationRepository, Depends(get_conversation_repository)],
    mode: Annotated[Mode | None, Query(description="Filter by assistant mode")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ConversationList:
    """List the signed-in student's conversations, newest first."""
    return service.list_conversations(
        repository,
        student_id=student_id,
        mode=mode,
        limit=limit,
        offset=offset,
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: int,
    student_id: Annotated[str, Depends(get_current_student_id)],
    repository: Annotated[ConversationRepository, Depends(get_conversation_repository)],
) -> ConversationDetail:
    """Open one of the signed-in student's conversations, with messages and sources."""
    return service.get_conversation(
        repository,
        student_id=student_id,
        conversation_id=conversation_id,
    )
