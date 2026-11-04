"""HTTP endpoints for auth. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth import service
from app.auth.schemas import LoginRequest, LoginResponse
from app.core.errors import ErrorResponse, UnauthorizedError

router = APIRouter(prefix="/auth", tags=["auth"])

_bearer = HTTPBearer(auto_error=False)


def require_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> None:
    """Mock: only checks that a bearer token is present. Real verification comes later."""
    if credentials is None:
        raise UnauthorizedError("Missing bearer token")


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
