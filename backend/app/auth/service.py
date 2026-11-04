"""Auth logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from app.auth.schemas import LoginRequest, LoginResponse

MOCK_LOGIN = LoginResponse(access_token="mock-token")


def login(_: LoginRequest) -> LoginResponse:
    """Mock: accepts any credentials. The real check replaces this in the login sub-task."""
    return MOCK_LOGIN
