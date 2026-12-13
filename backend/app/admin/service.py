"""Admin logic: the admin's sign-in and token, and managing student accounts.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

import hmac
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.admin.schemas import AdminStudent, NewStudent
from app.auth.schemas import LoginResponse
from app.auth.service import _ensure_not_registered, check_password_strength, hash_password
from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.db.models import Student, StudentCredential


# POST /admin/login: sign the admin in with the username and password from the settings. Both
# are compared in constant time, and a wrong one gives the same error as a wrong student login.
# An empty ADMIN_PASSWORD turns admin sign-in off.
def login(username: str, password: str) -> LoginResponse:
    settings = get_settings()
    expected = settings.admin_password.get_secret_value()
    username_ok = hmac.compare_digest(username.encode(), settings.admin_username.encode())
    password_ok = hmac.compare_digest(password.encode(), expected.encode())
    if not expected or not (username_ok and password_ok):
        raise AppError("Wrong username or password", code="invalid_credentials", status_code=401)
    claims = {
        "sub": "admin",
        "purpose": "admin",
        "exp": datetime.now(UTC) + timedelta(minutes=settings.jwt_expire_minutes),
    }
    token = jwt.encode(claims, settings.jwt_secret.get_secret_value(), settings.jwt_algorithm)
    return LoginResponse(access_token=token)


# Tell an admin token from anything else. Student routes refuse it, because the student token
# check only accepts tokens whose purpose is "access".
def is_admin_token(token: str) -> bool:
    settings = get_settings()
    try:
        claims = jwt.decode(
            token, settings.jwt_secret.get_secret_value(), algorithms=[settings.jwt_algorithm]
        )
    except jwt.InvalidTokenError:
        return False
    return claims.get("purpose") == "admin"


# The API shape of one account.
def _admin_student(student: Student) -> AdminStudent:
    return AdminStudent(
        id=student.id,
        email=student.credentials.email,
        name=student.name,
        student_no=student.student_no,
        record_source=student.record_source,
        created_at=student.created_at,
    )


# GET /admin/students: every account that can sign in, newest first.
def list_students(db: Session) -> list[AdminStudent]:
    students = db.scalars(
        select(Student).join(Student.credentials).order_by(Student.created_at.desc(), Student.id)
    )
    return [_admin_student(student) for student in students]


# POST /admin/students: create an account with the same password rules as registration.
# The email and the university ID can each belong to one account only.
def create_student(db: Session, body: NewStudent) -> AdminStudent:
    email = body.email.lower()
    _ensure_not_registered(db, email)
    if body.student_no is not None and db.scalar(
        select(Student.id).where(Student.student_no == body.student_no)
    ):
        raise AppError(
            "This student ID is already linked to another account.",
            code="student_no_taken",
            status_code=409,
        )
    check_password_strength(body.password)

    student = Student(name=body.name, student_no=body.student_no)
    student.credentials = StudentCredential(email=email, password_hash=hash_password(body.password))
    db.add(student)
    db.commit()
    db.refresh(student)
    return _admin_student(student)


# DELETE /admin/students/{account_id}: delete an account with everything it owns.
# The database removes the login, enrollments, conversations and messages through its
# ON DELETE CASCADE keys.
def delete_student(db: Session, account_id: int) -> None:
    deleted = db.execute(delete(Student).where(Student.id == account_id)).rowcount
    if not deleted:
        raise NotFoundError("Student not found")
    db.commit()
