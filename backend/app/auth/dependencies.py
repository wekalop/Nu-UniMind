"""Shared auth dependencies. Every protected route gets the student id from here.

Mock until the JWT sub-task: a token `mock-<student_id>` stands in for a verified JWT.
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.service import MOCK_TOKEN_PREFIX
from app.core.errors import UnauthorizedError

_bearer = HTTPBearer(auto_error=False)


# Read the student id from the `Authorization: Bearer mock-<student_id>` header.
# Rejects a missing or malformed token with 401. The real JWT check replaces this later.
def get_current_student_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    token = credentials.credentials if credentials else ""
    student_id = token.removeprefix(MOCK_TOKEN_PREFIX)
    if not token.startswith(MOCK_TOKEN_PREFIX) or not student_id:
        raise UnauthorizedError("Missing or invalid token")
    return student_id
