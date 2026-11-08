"""Auth logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from app.auth.schemas import (
    LoginRequest,
    LoginResponse,
    RequestCodeRequest,
    RequestCodeResponse,
    SetPasswordRequest,
    VerifyCodeRequest,
    VerifyCodeResponse,
)
from app.core.email import EmailSender
from app.core.errors import AppError

UNIVERSITY_DOMAIN = "nu.edu.eg"
CODE_TTL_SECONDS = 600

MOCK_TOKEN_PREFIX = "mock-"
MOCK_STUDENT_ID = "STU-001"
MOCK_WRONG_PASSWORD = "wrong-password"
MOCK_WRONG_CODE = "000000"
MOCK_LOGIN = LoginResponse(access_token=f"{MOCK_TOKEN_PREFIX}{MOCK_STUDENT_ID}")


def university_email(username: str) -> str:
    return f"{username.lower()}@{UNIVERSITY_DOMAIN}"


# Email the 6-digit registration code to the student's university address.
def send_verification_code(sender: EmailSender, email: str, code: str) -> None:
    sender.send(
        email,
        "Your UniMind verification code",
        f"Your UniMind verification code is {code}.\n\n"
        f"It expires in {CODE_TTL_SECONDS // 60} minutes. "
        "If you did not ask for it, you can ignore this email.",
    )


def login(request: LoginRequest) -> LoginResponse:
    """Mock: any credentials log in as STU-001, except the password `wrong-password`.

    The real check replaces this in the login sub-task.
    """
    if request.password == MOCK_WRONG_PASSWORD:
        raise AppError("Wrong email or password", code="invalid_credentials", status_code=401)
    return MOCK_LOGIN


def request_code(request: RequestCodeRequest) -> RequestCodeResponse:
    """Mock: pretends to email a code. The registration sub-task sends a real one."""
    return RequestCodeResponse(
        email=university_email(request.username), expires_in_seconds=CODE_TTL_SECONDS
    )


def verify_code(request: VerifyCodeRequest) -> VerifyCodeResponse:
    """Mock: every 6-digit code works except `000000`."""
    if request.code == MOCK_WRONG_CODE:
        raise AppError("Wrong or expired code", code="invalid_code", status_code=400)
    return VerifyCodeResponse(registration_token=f"mock-registration-{request.username.lower()}")


def set_password(_: SetPasswordRequest) -> LoginResponse:
    """Mock: creates no account and signs the student in as STU-001."""
    return MOCK_LOGIN
