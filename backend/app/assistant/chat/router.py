"""HTTP endpoints for chat. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.assistant.chat import service
from app.assistant.chat.schemas import ChatRequest, ChatResponse
from app.auth.dependencies import get_current_student_id
from app.core.errors import ErrorResponse
from app.db.session import get_db

router = APIRouter(prefix="/chat", tags=["chat"])

_examples = {
    mode: {"value": example.model_dump()} for mode, example in service.EXAMPLE_ANSWERS.items()
}


# Answer a question from the signed-in student in the chosen mode, and save it to history.
@router.post(
    "",
    response_model=ChatResponse,
    responses={
        200: {
            "content": {
                "application/json": {"examples": _examples},
                "text/event-stream": {"schema": {"type": "string"}},
            }
        },
        401: {"model": ErrorResponse, "description": "Missing or invalid token"},
        404: {"model": ErrorResponse, "description": "Conversation not found"},
        422: {
            "model": ErrorResponse,
            "description": "Invalid request body, or a conversation of the other assistant",
        },
        503: {"model": ErrorResponse, "description": "Document search or LLM unavailable"},
    },
)
def post_chat(
    body: ChatRequest,
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> ChatResponse | StreamingResponse:
    service.check_conversation(db, student_id, body)
    if body.stream:
        return StreamingResponse(
            service.stream(db, student_id, body),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return service.answer(db, student_id, body)
