"""HTTP endpoints for auth. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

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
from app.core.email import EmailSender, get_email_sender
from app.core.errors import ErrorResponse
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["auth"])

_invalid_body = {422: {"model": ErrorResponse, "description": "Invalid request body"}}


# POST /auth/login: sign in with email and password and get a token.
@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        401: {"model": ErrorResponse, "description": "Wrong email or password"},
        **_invalid_body,
    },
)
def login(body: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> LoginResponse:
    """Sign in with the university email and password. Returns a JWT to send as
    `Authorization: Bearer <token>`."""
    return service.login(db, body)


# The email sender as a FastAPI dependency, so tests can swap in a fake one.
def email_sender() -> EmailSender:
    return get_email_sender()


# POST /auth/register/request-code: start registration by emailing a code.
@router.post(
    "/register/request-code",
    response_model=RequestCodeResponse,
    responses={
        409: {"model": ErrorResponse, "description": "Email already registered"},
        429: {"model": ErrorResponse, "description": "A code was sent less than a minute ago"},
        **_invalid_body,
    },
)
def request_code(
    body: RequestCodeRequest,
    db: Annotated[Session, Depends(get_db)],
    sender: Annotated[EmailSender, Depends(email_sender)],
) -> RequestCodeResponse:
    """Email a 6-digit code to `<username>@nu.edu.eg`."""
    return service.request_code(db, sender, body)


# POST /auth/register/verify: check the emailed code and get a registration token.
@router.post(
    "/register/verify",
    response_model=VerifyCodeResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Wrong code, expired code or too many tries"},
        **_invalid_body,
    },
)
def verify_code(
    body: VerifyCodeRequest, db: Annotated[Session, Depends(get_db)]
) -> VerifyCodeResponse:
    return service.verify_code(db, body)


# POST /auth/register/password: create the account and get a login token.
@router.post(
    "/register/password",
    response_model=LoginResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Registration token expired or invalid"},
        409: {"model": ErrorResponse, "description": "Email already registered"},
        **_invalid_body,
    },
)
def set_password(
    body: SetPasswordRequest, db: Annotated[Session, Depends(get_db)]
) -> LoginResponse:
    """Set the password and sign the new student in."""
    return service.set_password(db, body)
