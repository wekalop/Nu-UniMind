"""Record logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, UnauthorizedError
from app.db.models import Student
from app.records.schemas import Profile, ProfileIn, StudentRecord, StudentRecordIn


def save_record(_student_id: str, record: StudentRecordIn) -> StudentRecord:
    """Mock: echoes the record back. The real version validates it and saves it."""
    return StudentRecord(**record.model_dump(), source="self")


# The student behind the token; a token for a deleted account is no longer valid.
def _student(db: Session, student_id: str) -> Student:
    student = db.get(Student, int(student_id))
    if student is None or student.credentials is None:
        raise UnauthorizedError("Missing or invalid token")
    return student


# The profile as the API returns it.
def _profile(student: Student) -> Profile:
    return Profile(
        email=student.credentials.email, name=student.name, student_no=student.student_no
    )


# GET /me: the signed-in student's own profile.
def get_profile(db: Session, student_id: str) -> Profile:
    return _profile(_student(db, student_id))


# PUT /me/profile: save the student's name and university ID. An ID can belong to one
# account only.
def save_profile(db: Session, student_id: str, body: ProfileIn) -> Profile:
    student = _student(db, student_id)
    owner = db.scalar(select(Student.id).where(Student.student_no == body.student_no))
    if owner is not None and owner != student.id:
        raise AppError(
            "This student ID is already linked to another account.",
            code="student_no_taken",
            status_code=409,
        )
    student.name = body.name
    student.student_no = body.student_no
    db.commit()
    return _profile(student)
