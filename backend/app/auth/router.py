"""HTTP endpoints for auth. Keep logic in `service.py`."""

from fastapi import APIRouter

from app.auth import service
from app.auth.schemas import (
    LoginRequest,
    LoginResponse,
    RequestCodeRequest,
    RequestCodeResponse,
    SetPasswordRequest,
    VerifyCodeRequest,
    VerifyCodeResponse,
)
from app.core.errors import ErrorResponse

router = APIRouter(prefix="/auth", tags=["auth"])

_invalid_body = {422: {"model": ErrorResponse, "description": "Invalid request body"}}


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        200: {"content": {"application/json": {"example": service.MOCK_LOGIN.model_dump()}}},
        401: {"model": ErrorResponse, "description": "Wrong email or password"},
        **_invalid_body,
    },
)
# POST /auth/login: sign in with email and password and get a token.
def login(body: LoginRequest) -> LoginResponse:
    return service.login(body)


# POST /auth/register/request-code: start registration by emailing a code.
@router.post("/register/request-code", response_model=RequestCodeResponse, responses=_invalid_body)
def request_code(body: RequestCodeRequest) -> RequestCodeResponse:
    """Email a 6-digit code to `<username>@nu.edu.eg`."""
    return service.request_code(body)


@router.post(
    "/register/verify",
    response_model=VerifyCodeResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Wrong or expired code"},
        **_invalid_body,
    },
)
# POST /auth/register/verify: check the emailed code and get a registration token.
def verify_code(body: VerifyCodeRequest) -> VerifyCodeResponse:
    return service.verify_code(body)


# POST /auth/register/password: set the password and get a login token.
@router.post("/register/password", response_model=LoginResponse, responses=_invalid_body)
def set_password(body: SetPasswordRequest) -> LoginResponse:
    """Set the password and sign the new student in."""
    return service.set_password(body)
