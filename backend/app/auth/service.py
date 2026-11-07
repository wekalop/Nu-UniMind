"""Auth logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from app.auth.schemas import LoginRequest, LoginResponse
from app.core.errors import AppError

MOCK_TOKEN_PREFIX = "mock-"
MOCK_STUDENT_ID = "STU-001"
MOCK_WRONG_PASSWORD = "wrong-password"
MOCK_LOGIN = LoginResponse(access_token=f"{MOCK_TOKEN_PREFIX}{MOCK_STUDENT_ID}")


def login(request: LoginRequest) -> LoginResponse:
    """Mock: any credentials log in as STU-001, except the password `wrong-password`.

    The real check replaces this in the login sub-task.
    """
    if request.password == MOCK_WRONG_PASSWORD:
        raise AppError("Wrong email or password", code="invalid_credentials", status_code=401)
    return MOCK_LOGIN
