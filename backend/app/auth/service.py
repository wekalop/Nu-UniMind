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


# Stop registration when this email already has an account.
def _ensure_not_registered(db: Session, email: str) -> None:
    taken = db.scalar(select(StudentCredential).where(StudentCredential.email == email))
    if taken is not None:
        raise AppError(
            "This email is already registered. Sign in instead.",
            code="already_registered",
            status_code=409,
        )


# Short-lived signed token that proves the email was verified. Only set_password accepts it.
def _registration_token(email: str) -> str:
    settings = get_settings()
    claims = {
        "sub": email,
        "purpose": "register",
        "exp": _now() + timedelta(minutes=REGISTRATION_TOKEN_MINUTES),
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), settings.jwt_algorithm)


# Read the email back from a registration token, or refuse an expired or forged one.
def _email_from_registration_token(token: str) -> str:
    settings = get_settings()
    try:
        claims = jwt.decode(
            token, settings.jwt_secret.get_secret_value(), algorithms=[settings.jwt_algorithm]
        )
    except jwt.InvalidTokenError:
        claims = {}
    if claims.get("purpose") != "register" or not claims.get("sub"):
        raise AppError(
            "Registration expired. Start again.", code="registration_expired", status_code=400
        )
    return claims["sub"]


# Step 1: make a new code for the username, email it, and save only its hash.
# Refuses an email that is already registered, and a resend within the cooldown.
def request_code(
    db: Session, sender: EmailSender, request: RequestCodeRequest
) -> RequestCodeResponse:
    email = university_email(request.username)
    _ensure_not_registered(db, email)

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


# Step 2: check the code. A wrong code uses up one try; the right one returns a
# registration token and deletes the code so it cannot be used again.
def verify_code(db: Session, request: VerifyCodeRequest) -> VerifyCodeResponse:
    email = university_email(request.username)
    row = db.scalar(select(VerificationCode).where(VerificationCode.email == email))
    if row is None or row.expires_at <= _now():
        raise AppError(
            "This code has expired. Ask for a new one.", code="code_expired", status_code=400
        )
    if row.tries >= MAX_CODE_TRIES:
        raise AppError(
            "Too many wrong tries. Ask for a new code.", code="too_many_tries", status_code=400
        )
    if not hmac.compare_digest(row.code_hash, _hash_code(request.code)):
        row.tries += 1
        db.commit()
        tries_left = MAX_CODE_TRIES - row.tries
        raise AppError(
            f"Wrong code. {tries_left} tries left.", code="invalid_code", status_code=400
        )

    db.delete(row)
    db.commit()
    return VerifyCodeResponse(registration_token=_registration_token(email))


# Step 3: create the student and their login, then sign them in.
def set_password(db: Session, request: SetPasswordRequest) -> LoginResponse:
    email = _email_from_registration_token(request.registration_token)
    _ensure_not_registered(db, email)

    student = Student()
    student.credentials = StudentCredential(
        email=email, password_hash=hash_password(request.password)
    )
    db.add(student)
    db.commit()
    return LoginResponse(access_token=create_access_token(student.id))
