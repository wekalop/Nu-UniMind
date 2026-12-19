"""Student record reads for the assistant pipeline.

This module owns the student-record contract used by the RAG pipeline.
`getStudentData` reads the real student record from PostgreSQL (task 8).
"""

from __future__ import annotations

from typing import Literal, TypedDict

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import NotFoundError
from app.db.models import Curriculum, Enrollment, Student, TranscriptTerm
from app.db.session import get_sessionmaker


class StudentCourseData(TypedDict):
    """One course row in the student's record (DB enrollment contract)."""

    code: str
    title: str
    term: str
    grade: str | None
    status: Literal["completed", "in_progress", "withdrawn"]


class TermData(TypedDict):
    term: str
    term_gpa: float
    overall_gpa: float
    attempted_credits: float
    earned_credits: float


class StudentData(TypedDict):
    """Student record contract consumed by the Academic RAG pipeline.

    `curriculum_version` is the version the student follows (not the newest).
    """

    student_id: str
    program: str
    program_code: str
    curriculum_version: str
    courses: list[StudentCourseData]
    overall_gpa: float | None
    term_history: list[TermData]


# Bylaw vector search filters use a short program code; the DB stores the program name.
_PROGRAM_CODES = {
    "BSc Artificial Intelligence": "bsc-ai",
    "BSc Biomedical Informatics": "bsc-bi",
    "BSc Computer Science": "bsc-cs",
}


def _program_code(program_name: str) -> str:
    try:
        return _PROGRAM_CODES[program_name]
    except KeyError as exc:
        raise ValueError(f"No program_code mapping for program {program_name!r}") from exc


def _term_order(report: TranscriptTerm) -> tuple[int, int]:
    season, year = report.term.split()
    return int(year), ("Spring", "Summer", "Fall").index(season)


def _load_student_data(student_id: str | int, session: Session) -> StudentData:
    try:
        student_db_id = int(student_id)
    except (TypeError, ValueError) as exc:
        raise NotFoundError("Student not found") from exc

    stmt = (
        select(Student)
        .where(Student.id == student_db_id)
        .options(
            joinedload(Student.curriculum).joinedload(Curriculum.program),
            selectinload(Student.enrollments).joinedload(Enrollment.course),
        )
    )
    student = session.scalar(stmt)
    if student is None:
        raise NotFoundError("Student not found")
    if student.curriculum is None or student.curriculum.program is None:
        raise NotFoundError("Student record is not set up")

    program = student.curriculum.program
    enrollments = sorted(student.enrollments, key=lambda enrollment: enrollment.id or 0)
    courses: list[StudentCourseData] = [
        {
            "code": enrollment.course.code,
            "title": enrollment.course.title,
            "term": enrollment.term,
            "grade": enrollment.grade,
            "status": enrollment.status,  # type: ignore[typeddict-item]
        }
        for enrollment in enrollments
    ]

    reports = session.scalars(select(TranscriptTerm).where(TranscriptTerm.student_id == student.id))
    history: list[TermData] = [
        {
            "term": report.term,
            "term_gpa": report.term_gpa,
            "overall_gpa": report.overall_gpa,
            "attempted_credits": report.attempted_credits,
            "earned_credits": report.earned_credits,
        }
        for report in sorted(reports, key=_term_order)
    ]
    return {
        "student_id": str(student.id),
        "program": program.name,
        "program_code": _program_code(program.name),
        "curriculum_version": student.curriculum.version,
        "courses": courses,
        "overall_gpa": history[-1]["overall_gpa"] if history else None,
        "term_history": history,
    }


class StudentRepository:
    """Reads student academic data."""

    @staticmethod
    def getStudentData(student_id: str | int, *, session: Session | None = None) -> StudentData:
        """Return the student's record from PostgreSQL.

        Name mirrors the story/pipeline contract (`getStudentData`).
        The shape is the contract for the RAG pipeline:
        - student_id: the requested student
        - program / program_code: the student's program
        - curriculum_version: the version the student follows (not the newest)
        - courses: taken courses with term, grade, and status
        - term_history: confirmed reports, oldest first
        - overall_gpa: latest reported cumulative GPA, or None without a report
        """
        if session is not None:
            return _load_student_data(student_id, session)

        with get_sessionmaker()() as owned_session:
            return _load_student_data(student_id, owned_session)
