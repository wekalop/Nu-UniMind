"""HTTP endpoints for auth. Keep logic in `service.py`."""

from fastapi import APIRouter

from app.auth import service
from app.auth.schemas import LoginRequest, LoginResponse
from app.core.errors import ErrorResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        200: {"content": {"application/json": {"example": service.MOCK_LOGIN.model_dump()}}},
        401: {"model": ErrorResponse, "description": "Wrong email or password"},
        422: {"model": ErrorResponse, "description": "Invalid request body"},
    },
)
def login(body: LoginRequest) -> LoginResponse:
    return service.login(body)
