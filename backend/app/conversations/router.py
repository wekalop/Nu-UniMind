"""HTTP endpoints for conversation history. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_student_id
from app.conversations import service
from app.conversations.schemas import (
    ConversationDetail,
    ConversationList,
    ConversationRename,
    ConversationSummary,
    Mode,
)
from app.core.errors import ErrorResponse
from app.db.session import get_db

router = APIRouter(
    prefix="/conversations",
    tags=["conversations"],
    responses={401: {"model": ErrorResponse, "description": "Missing or invalid token"}},
)

_invalid_query = {422: {"model": ErrorResponse, "description": "Invalid query parameters"}}
_invalid_body = {422: {"model": ErrorResponse, "description": "Invalid request body"}}
_not_found = {404: {"model": ErrorResponse, "description": "Conversation not found"}}


@router.get("", response_model=ConversationList, responses=_invalid_query)
def list_conversations(
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
    mode: Annotated[Mode | None, Query(description="Filter by assistant mode")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ConversationList:
    """List the signed-in student's conversations, newest first."""
    return service.list_conversations(db, student_id, mode=mode, limit=limit, offset=offset)


@router.get("/{conversation_id}", response_model=ConversationDetail, responses=_not_found)
def get_conversation(
    conversation_id: int,
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> ConversationDetail:
    """Open one of the signed-in student's conversations, with messages and sources."""
    return service.get_conversation(db, student_id, conversation_id)


@router.patch(
    "/{conversation_id}",
    response_model=ConversationSummary,
    responses={**_invalid_body, **_not_found},
)
def rename_conversation(
    conversation_id: int,
    body: ConversationRename,
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> ConversationSummary:
    """Rename one of the signed-in student's conversations."""
    return service.rename_conversation(db, student_id, conversation_id, body.title)


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_not_found,
)
def delete_conversation(
    conversation_id: int,
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Delete one of the signed-in student's conversations."""
    service.delete_conversation(db, student_id, conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
