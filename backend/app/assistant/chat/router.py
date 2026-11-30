"""HTTP endpoints for chat. Keep logic in `service.py`."""

from fastapi import APIRouter, Depends

from app.assistant.chat import service
from app.assistant.chat.schemas import ChatRequest, ChatResponse
from app.auth.dependencies import get_current_student_id
from app.core.errors import ErrorResponse

router = APIRouter(prefix="/chat", tags=["chat"])

_examples = {
    mode: {"value": example.model_dump()} for mode, example in service.EXAMPLE_ANSWERS.items()
}


# Answer a question from the signed-in student in the chosen mode.
@router.post(
    "",
    response_model=ChatResponse,
    dependencies=[Depends(get_current_student_id)],
    responses={
        200: {"content": {"application/json": {"examples": _examples}}},
        401: {"model": ErrorResponse, "description": "Missing or invalid token"},
        422: {"model": ErrorResponse, "description": "Invalid request body"},
        503: {"model": ErrorResponse, "description": "Document search or LLM unavailable"},
    },
)
def post_chat(body: ChatRequest) -> ChatResponse:
    return service.answer(body)
