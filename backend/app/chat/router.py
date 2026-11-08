"""HTTP endpoints for chat. Keep logic in `service.py`."""

from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_student_id
from app.chat import service
from app.chat.schemas import ChatRequest, ChatResponse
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
# POST /chat: needs a token, takes {mode, question} and returns the answer with sources.
def post_chat(body: ChatRequest) -> ChatResponse:
    return service.answer(body)
