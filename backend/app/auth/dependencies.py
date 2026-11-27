"""Shared auth dependencies. Every protected route gets the student id from here."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.service import read_access_token
from app.core.errors import UnauthorizedError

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
