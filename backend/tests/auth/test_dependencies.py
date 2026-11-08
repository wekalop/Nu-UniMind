import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.auth.dependencies import get_current_student_id
from app.core.errors import UnauthorizedError


# Build the credentials object FastAPI passes for a bearer token.
def _bearer(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


# A mock token gives back the student id inside it.
def test_reads_student_id_from_mock_token():
    assert get_current_student_id(_bearer("mock-STU-002")) == "STU-002"


# No token, an empty id or a non-mock token is rejected.
@pytest.mark.parametrize("credentials", [None, _bearer("mock-"), _bearer("other")])
def test_rejects_missing_or_invalid_token(credentials):
    with pytest.raises(UnauthorizedError):
        get_current_student_id(credentials)
