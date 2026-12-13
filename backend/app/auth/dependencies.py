"""Shared auth dependencies. Every protected route gets the student id from here."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.service import is_admin_token, read_access_token
from app.core.errors import ForbiddenError, UnauthorizedError

_bearer = HTTPBearer(auto_error=False)


# Read the student id from the `Authorization: Bearer <token>` header.
# Rejects a missing, forged or expired token with 401.
def get_current_student_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    student_id = read_access_token(credentials.credentials) if credentials else None
    if student_id is None:
        raise UnauthorizedError("Missing or invalid token")
    return student_id


# Let only the admin through. No token or a broken one gives 401; a valid student token gives
# 403, so a signed-in student learns the page is not for them.
def require_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> None:
    token = credentials.credentials if credentials else ""
    if token and is_admin_token(token):
        return
    if token and read_access_token(token) is not None:
        raise ForbiddenError("Only admins can do this")
    raise UnauthorizedError("Missing or invalid token")
