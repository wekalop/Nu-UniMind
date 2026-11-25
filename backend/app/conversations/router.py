"""HTTP endpoints for conversation history. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.auth.dependencies import get_current_student_id
from app.conversations import service
from app.conversations.schemas import ConversationDetail, ConversationList, Mode
from app.core.errors import ErrorResponse

router = APIRouter(
    prefix="/conversations",
    tags=["conversations"],
    responses={401: {"model": ErrorResponse, "description": "Missing or invalid token"}},
)

_invalid_query = {422: {"model": ErrorResponse, "description": "Invalid query parameters"}}
_not_found = {404: {"model": ErrorResponse, "description": "Conversation not found"}}


@router.get("", response_model=ConversationList, responses=_invalid_query)
def list_conversations(
    student_id: Annotated[str, Depends(get_current_student_id)],
    mode: Annotated[Mode | None, Query(description="Filter by assistant mode")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ConversationList:
    """List the signed-in student's conversations, newest first."""
    return service.list_conversations(student_id, mode=mode, limit=limit, offset=offset)


@router.get("/{conversation_id}", response_model=ConversationDetail, responses=_not_found)
def get_conversation(
    conversation_id: int,
    student_id: Annotated[str, Depends(get_current_student_id)],
) -> ConversationDetail:
    """Open one of the signed-in student's conversations, with messages and sources."""
    return service.get_conversation(student_id, conversation_id)
