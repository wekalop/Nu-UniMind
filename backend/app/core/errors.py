"""Uniform error responses.

Every error leaves the API as:
    {"error": {"code": "...", "message": "...", "request_id": "..."}}

Raise `AppError` (or a subclass) for expected failures. Anything else is logged with its
stack trace by `RequestContextMiddleware` and returned as a generic 500, so internals never leak
to the client.
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_var

logger = logging.getLogger(__name__)


# The inside of an error response (documents the error format in OpenAPI).
class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str
    details: object | None = None


# Every error body: {"error": {code, message, request_id}}.
class ErrorResponse(BaseModel):
    error: ErrorDetail


# Raise for expected failures; it becomes a clean error response with this status.
class AppError(Exception):
    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "bad_request"

    # Store the message, and optionally override the default code and status.
    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


# 404 for something that does not exist.
class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


# 401 for a missing or invalid token.
class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "unauthorized"


# 403 for an action the student is not allowed to do.
class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"


# Build the error JSON, adding the current request id.
def _error_body(code: str, message: str, details: object | None = None) -> dict:
    error: dict = {"code": code, "message": message, "request_id": request_id_var.get()}
    if details is not None:
        error["details"] = details
    return {"error": error}


# Turn an AppError into its error response and log it as a warning.
async def _app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    logger.warning("AppError %s: %s", exc.code, exc.message)
    return JSONResponse(status_code=exc.status_code, content=_error_body(exc.code, exc.message))


# Turn FastAPI/Starlette HTTP errors (like an unknown route) into the error format.
async def _http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_body("http_error", str(exc.detail)),
        headers=getattr(exc, "headers", None),
    )


# Turn an invalid request body into a 422 in the error format.
async def _validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=_error_body("validation_error", "Invalid request", details=exc.errors()),
    )


# Generic 500 that never leaks internal details.
def internal_error_response() -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=_error_body("internal_error", "Something went wrong"),
    )


# Attach all the error handlers above to the app.
def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
