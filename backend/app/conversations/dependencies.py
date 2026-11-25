"""Dependency wiring for conversation history.

Temporary until Hassan's verified-JWT dependency lands: tokens shaped
`Bearer mock-<student_id>` stand in for a real access token. The route, service and
schemas do not change when this is replaced.
"""

from fastapi import Header

from app.conversations.repository import (
    ConversationRepository,
    InMemoryConversationRepository,
)
from app.core.errors import AppError

_MOCK_PREFIX = "mock-"

_repository: ConversationRepository = InMemoryConversationRepository()


def get_conversation_repository() -> ConversationRepository:
    return _repository


def get_current_student_id(authorization: str | None = Header(default=None)) -> str:
    """Resolve the signed-in student from the Authorization header."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.startswith(_MOCK_PREFIX):
        raise AppError("Missing or invalid token", code="unauthorized", status_code=401)

    student_id = token[len(_MOCK_PREFIX) :]
    if not student_id:
        raise AppError("Missing or invalid token", code="unauthorized", status_code=401)
    return student_id
