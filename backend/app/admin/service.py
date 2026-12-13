"""Admin logic for student accounts.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.admin.schemas import AdminStudent, NewStudent
from app.auth.service import _ensure_not_registered, check_password_strength, hash_password
from app.core.errors import AppError, NotFoundError
from app.db.models import Student, StudentCredential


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
