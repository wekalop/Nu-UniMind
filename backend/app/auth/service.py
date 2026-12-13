"""Auth logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.schemas import (
    LoginRequest,
    LoginResponse,
    RequestCodeRequest,
    RequestCodeResponse,
    ResetPasswordRequest,
    ResetTokenResponse,
    SetPasswordRequest,
    VerifyCodeRequest,
    VerifyCodeResponse,
)
from app.core.config import get_settings
from app.core.email import EmailSender
from app.core.errors import AppError
from app.db.models import Student, StudentCredential, VerificationCode

UNIVERSITY_DOMAIN = "nu.edu.eg"
CODE_TTL_SECONDS = 600
RESEND_COOLDOWN_SECONDS = 60
MAX_CODE_TRIES = 5
REGISTRATION_TOKEN_MINUTES = 15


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


# Sign in: find the login by email and check the password against its bcrypt hash.
# A wrong email and a wrong password give the same error, so emails cannot be guessed.
def login(db: Session, request: LoginRequest) -> LoginResponse:
    email = request.email.strip().lower()
    password = request.password.encode()
    login = db.scalar(select(StudentCredential).where(StudentCredential.email == email))
    if (
        login is None
        or len(password) > 72
        or not bcrypt.checkpw(password, login.password_hash.encode())
    ):
        raise AppError("Wrong email or password", code="invalid_credentials", status_code=401)
    return LoginResponse(access_token=create_access_token(login.student_id))


# Make the signed login token (JWT). It holds the student id and expires after
# JWT_EXPIRE_MINUTES.
def create_access_token(student_id: int | str) -> str:
    settings = get_settings()
    claims = {
        "sub": str(student_id),
        "purpose": "access",
        "exp": _now() + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), settings.jwt_algorithm)


# Check a login token and return the student id inside it, or None when the token is
# missing, forged, expired or not a login token (a registration token is refused).
def read_access_token(token: str) -> str | None:
    settings = get_settings()
    try:
        claims = jwt.decode(
            token, settings.jwt_secret.get_secret_value(), algorithms=[settings.jwt_algorithm]
        )
    except jwt.InvalidTokenError:
        return None
    if claims.get("purpose") != "access" or not claims.get("sub"):
        return None
    return claims["sub"]


# Sign the admin in with the username and password from the settings. Both are compared in
# constant time, and a wrong one gives the same error as a wrong student login.
def admin_login(username: str, password: str) -> LoginResponse:
    settings = get_settings()
    expected = settings.admin_password.get_secret_value()
    username_ok = hmac.compare_digest(username.encode(), settings.admin_username.encode())
    password_ok = hmac.compare_digest(password.encode(), expected.encode())
    if not expected or not (username_ok and password_ok):
        raise AppError("Wrong username or password", code="invalid_credentials", status_code=401)
    claims = {
        "sub": "admin",
        "purpose": "admin",
        "exp": _now() + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return LoginResponse(
        access_token=jwt.encode(
            claims, settings.jwt_secret.get_secret_value(), settings.jwt_algorithm
        )
    )


# Tell an admin token from anything else. Student routes refuse it, because
# read_access_token only accepts tokens whose purpose is "access".
def is_admin_token(token: str) -> bool:
    settings = get_settings()
    try:
        claims = jwt.decode(
            token, settings.jwt_secret.get_secret_value(), algorithms=[settings.jwt_algorithm]
        )
    except jwt.InvalidTokenError:
        return False
    return claims.get("purpose") == "admin"


# The current time, always timezone-aware, so it compares with the database values.
def _now() -> datetime:
    return datetime.now(UTC)


# Hash a 6-digit code with the app secret, so the database never holds a usable code.
def _hash_code(code: str) -> str:
    secret = get_settings().jwt_secret.get_secret_value().encode()
    return hmac.new(secret, code.encode(), hashlib.sha256).hexdigest()


# Hash a password with bcrypt. bcrypt only reads the first 72 bytes, so longer ones are refused.
def hash_password(password: str) -> str:
    data = password.encode()
    if len(data) > 72:
        raise AppError("Password is too long.", code="password_too_long", status_code=400)
    return bcrypt.hashpw(data, bcrypt.gensalt()).decode()


# Refuse a weak password: it needs at least 8 characters, an uppercase letter, a number and
# a special character (anything that is not a letter or a number).
def check_password_strength(password: str) -> None:
    strong = (
        len(password) >= 8
        and any(c.isupper() for c in password)
        and any(c.isdigit() for c in password)
        and any(not c.isalnum() for c in password)
    )
    if not strong:
        raise AppError(
            "Use at least 8 characters with an uppercase letter, a number and a special character.",
            code="weak_password",
            status_code=400,
        )


# Stop registration when this email already has an account.
def _ensure_not_registered(db: Session, email: str) -> None:
    taken = db.scalar(select(StudentCredential).where(StudentCredential.email == email))
    if taken is not None:
        raise AppError(
            "This email is already registered. Sign in instead.",
            code="already_registered",
            status_code=409,
        )


# Stop password reset when this email has no account.
def _get_login(db: Session, email: str) -> StudentCredential:
    login = db.scalar(select(StudentCredential).where(StudentCredential.email == email))
    if login is None:
        raise AppError(
            "No account uses this email. Create an account instead.",
            code="no_account",
            status_code=404,
        )
    return login


# Short-lived signed token that proves the email was verified. `purpose` is "register" or
# "reset", so a token from one flow cannot be used in the other.
def _flow_token(email: str, purpose: str) -> str:
    settings = get_settings()
    claims = {
        "sub": email,
        "purpose": purpose,
        "exp": _now() + timedelta(minutes=REGISTRATION_TOKEN_MINUTES),
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), settings.jwt_algorithm)


# The registration token used by set_password.
def _registration_token(email: str) -> str:
    return _flow_token(email, "register")


# Read the email back from a flow token, or refuse an expired, forged or wrong-purpose one.
def _email_from_flow_token(token: str, purpose: str) -> str:
    settings = get_settings()
    try:
        claims = jwt.decode(
            token, settings.jwt_secret.get_secret_value(), algorithms=[settings.jwt_algorithm]
        )
    except jwt.InvalidTokenError:
        claims = {}
    if claims.get("purpose") != purpose or not claims.get("sub"):
        if purpose == "reset":
            raise AppError(
                "Password reset expired. Start again.", code="reset_expired", status_code=400
            )
        raise AppError(
            "Registration expired. Start again.", code="registration_expired", status_code=400
        )
    return claims["sub"]


# Make a new code for the email, send it, and save only its hash.
# Refuses a resend within the cooldown. Used by registration and password reset.
def _send_code(db: Session, sender: EmailSender, email: str) -> RequestCodeResponse:
    now = _now()
    row = db.scalar(select(VerificationCode).where(VerificationCode.email == email))
    if row is not None and now - row.last_sent_at < timedelta(seconds=RESEND_COOLDOWN_SECONDS):
        raise AppError(
            "Wait a minute before asking for a new code.", code="too_soon", status_code=429
        )

    code = f"{secrets.randbelow(1_000_000):06d}"
    send_verification_code(sender, email, code)

    if row is None:
        row = VerificationCode(email=email)
        db.add(row)
    row.code_hash = _hash_code(code)
    row.expires_at = now + timedelta(seconds=CODE_TTL_SECONDS)
    row.tries = 0
    row.last_sent_at = now
    db.commit()
    return RequestCodeResponse(email=email, expires_in_seconds=CODE_TTL_SECONDS)


# Check a code. A wrong code uses up one try; the right one is deleted so it cannot be
# used again. Used by registration and password reset.
def _check_code(db: Session, email: str, code: str) -> None:
    row = db.scalar(select(VerificationCode).where(VerificationCode.email == email))
    if row is None or row.expires_at <= _now():
        raise AppError(
            "This code has expired. Ask for a new one.", code="code_expired", status_code=400
        )
    if row.tries >= MAX_CODE_TRIES:
        raise AppError(
            "Too many wrong tries. Ask for a new code.", code="too_many_tries", status_code=400
        )
    if not hmac.compare_digest(row.code_hash, _hash_code(code)):
        row.tries += 1
        db.commit()
        tries_left = MAX_CODE_TRIES - row.tries
        raise AppError(
            f"Wrong code. {tries_left} tries left.", code="invalid_code", status_code=400
        )
    db.delete(row)
    db.commit()


# Registration step 1: email a code, unless the email already has an account.
def request_code(
    db: Session, sender: EmailSender, request: RequestCodeRequest
) -> RequestCodeResponse:
    email = university_email(request.username)
    _ensure_not_registered(db, email)
    return _send_code(db, sender, email)


# Registration step 2: check the code and return a registration token.
def verify_code(db: Session, request: VerifyCodeRequest) -> VerifyCodeResponse:
    email = university_email(request.username)
    _check_code(db, email, request.code)
    return VerifyCodeResponse(registration_token=_registration_token(email))


# Registration step 3: create the student and their login, then sign them in.
def set_password(db: Session, request: SetPasswordRequest) -> LoginResponse:
    email = _email_from_flow_token(request.registration_token, "register")
    _ensure_not_registered(db, email)
    check_password_strength(request.password)

    student = Student()
    student.credentials = StudentCredential(
        email=email, password_hash=hash_password(request.password)
    )
    db.add(student)
    db.commit()
    return LoginResponse(access_token=create_access_token(student.id))


# Password reset step 1: email a code, only if the email has an account.
def request_reset_code(
    db: Session, sender: EmailSender, request: RequestCodeRequest
) -> RequestCodeResponse:
    email = university_email(request.username)
    _get_login(db, email)
    return _send_code(db, sender, email)


# Password reset step 2: check the code and return a reset token.
def verify_reset_code(db: Session, request: VerifyCodeRequest) -> ResetTokenResponse:
    email = university_email(request.username)
    _check_code(db, email, request.code)
    return ResetTokenResponse(reset_token=_flow_token(email, "reset"))


# Password reset step 3: replace the password hash and sign the student in.
def reset_password(db: Session, request: ResetPasswordRequest) -> LoginResponse:
    email = _email_from_flow_token(request.reset_token, "reset")
    login = _get_login(db, email)
    check_password_strength(request.password)
    login.password_hash = hash_password(request.password)
    db.commit()
    return LoginResponse(access_token=create_access_token(login.student_id))
