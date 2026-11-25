"""HTTP endpoints for chat. Keep logic in `service.py`."""

from fastapi import APIRouter, Depends

from app.assistant.chat import service
from app.assistant.chat.schemas import ChatRequest, ChatResponse
from app.auth.dependencies import get_current_student_id
from app.core.errors import ErrorResponse

router = APIRouter(prefix="/chat", tags=["chat"])

_examples = {mode: {"value": mock.model_dump()} for mode, mock in service.MOCK_ANSWERS.items()}


@router.post(
    "",
    response_model=ChatResponse,
    dependencies=[Depends(get_current_student_id)],
    responses={
        200: {"content": {"application/json": {"examples": _examples}}},
        401: {"model": ErrorResponse, "description": "Missing or invalid token"},
        422: {"model": ErrorResponse, "description": "Invalid request body"},
    },
)
def post_chat(body: ChatRequest) -> ChatResponse:
    return service.answer(body)
