from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.auth.dependencies import get_current_student_id
from app.auth.service import _registration_token, create_access_token
from app.core.config import get_settings
from app.core.errors import UnauthorizedError


# Build the credentials object FastAPI passes for a bearer token.
def _bearer(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


# A token signed with the app secret but already expired.
def _expired_token() -> str:
    settings = get_settings()
    claims = {"sub": "7", "purpose": "access", "exp": datetime.now(UTC) - timedelta(minutes=1)}
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), settings.jwt_algorithm)


# A real login token gives back the student id inside it.
def test_reads_student_id_from_the_token():
    assert get_current_student_id(_bearer(create_access_token(7))) == "7"


# No token, garbage, an expired token, a registration token or a token signed with
# another secret are all rejected.
@pytest.mark.parametrize(
    "credentials",
    [
        None,
        _bearer("not-a-token"),
        _bearer(_expired_token()),
        _bearer(_registration_token("h.medhat2446@nu.edu.eg")),
        _bearer(jwt.encode({"sub": "7", "purpose": "access"}, "another-secret", "HS256")),
    ],
)
def test_rejects_missing_or_invalid_token(credentials):
    with pytest.raises(UnauthorizedError):
        get_current_student_id(credentials)
