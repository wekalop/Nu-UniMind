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


# Turn a username like `h.medhat2446` into `h.medhat2446@nu.edu.eg`.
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


# Mock login: any credentials sign in as STU-001, except the password `wrong-password`.
# The real email and password-hash check replaces this in KAN-15.
def login(request: LoginRequest) -> LoginResponse:
    if request.password == MOCK_WRONG_PASSWORD:
        raise AppError("Wrong email or password", code="invalid_credentials", status_code=401)
    return MOCK_LOGIN


# Mock: pretends to email a code and returns the address. KAN-46 sends a real one.
def request_code(request: RequestCodeRequest) -> RequestCodeResponse:
    return RequestCodeResponse(
        email=university_email(request.username), expires_in_seconds=CODE_TTL_SECONDS
    )


# Mock: every 6-digit code works except `000000`.
def verify_code(request: VerifyCodeRequest) -> VerifyCodeResponse:
    if request.code == MOCK_WRONG_CODE:
        raise AppError("Wrong or expired code", code="invalid_code", status_code=400)
    return VerifyCodeResponse(registration_token=f"mock-registration-{request.username.lower()}")


# Mock: creates no account and signs the student in as STU-001.
def set_password(_: SetPasswordRequest) -> LoginResponse:
    return MOCK_LOGIN
