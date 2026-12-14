"""Record logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from collections import Counter

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.catalog.service import get_curriculum
from app.core.errors import AppError, NotFoundError, UnauthorizedError
from app.db.models import Course, CurriculumCourse, Enrollment, Program, Student
from app.records.reminders import transcript_reminder_term
from app.records.schemas import Profile, ProfileIn, StudentRecord, StudentRecordIn


# PUT /me/record: replace the student's record with the one from onboarding. The program must
# belong to the faculty, and every course must be in the chosen curriculum.
def save_record(db: Session, student_id: str, record: StudentRecordIn) -> StudentRecord:
    student = _student(db, student_id)
    program = db.get(Program, record.program_id)
    if program is None or program.faculty_id != record.faculty_id:
        raise NotFoundError("Program not found in this faculty")
    curriculum = get_curriculum(db, record.program_id, record.curriculum_version)

    course_ids = dict(
        db.execute(
            select(Course.code, Course.id)
            .join(CurriculumCourse, CurriculumCourse.course_id == Course.id)
            .where(CurriculumCourse.curriculum_id == curriculum.id)
        ).all()
    )
    unknown = sorted({course.code for course in record.courses} - course_ids.keys())
    if unknown:
        raise AppError(
            f"Not in this curriculum: {', '.join(unknown)}",
            code="unknown_course",
            status_code=422,
        )
    repeated = [
        f"{code} ({term})"
        for (code, term), times in Counter((c.code, c.term) for c in record.courses).items()
        if times > 1
    ]
    if repeated:
        raise AppError(
            f"Listed twice in the same term: {', '.join(repeated)}",
            code="duplicate_course",
            status_code=422,
        )

    db.execute(delete(Enrollment).where(Enrollment.student_id == student.id))
    db.add_all(
        Enrollment(
            student_id=student.id,
            course_id=course_ids[course.code],
            term=course.term,
            status=course.status,
            grade=course.grade,
        )
        for course in record.courses
    )
    student.curriculum_id = curriculum.id
    student.record_source = record.source
    db.commit()
    return StudentRecord(**record.model_dump())


# The student behind the token; a token for a deleted account is no longer valid.
def _student(db: Session, student_id: str) -> Student:
    student = db.get(Student, int(student_id))
    if student is None or student.credentials is None:
        raise UnauthorizedError("Missing or invalid token")
    return student


# The profile as the API returns it.
def _profile(db: Session, student: Student) -> Profile:
    curriculum = student.curriculum
    return Profile(
        email=student.credentials.email,
        name=student.name,
        student_no=student.student_no,
        program=curriculum.program.name if curriculum else None,
        curriculum_version=curriculum.version if curriculum else None,
        record_source=student.record_source,
        transcript_reminder_term=transcript_reminder_term(db, student),
    )


# GET /me: the signed-in student's own profile.
def get_profile(db: Session, student_id: str) -> Profile:
    return _profile(db, _student(db, student_id))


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
    return _profile(db, student)
