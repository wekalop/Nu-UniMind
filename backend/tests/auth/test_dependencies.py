import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.auth.dependencies import get_current_student_id
from app.core.errors import UnauthorizedError


def _bearer(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_reads_student_id_from_mock_token():
    assert get_current_student_id(_bearer("mock-STU-002")) == "STU-002"


@pytest.mark.parametrize("credentials", [None, _bearer("mock-"), _bearer("other")])
def test_rejects_missing_or_invalid_token(credentials):
    with pytest.raises(UnauthorizedError):
        get_current_student_id(credentials)
