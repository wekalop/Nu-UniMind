"""Choose the transcript reminder using the recurring academic calendar."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import column, inspect, select, table
from sqlalchemy.orm import Session

from app.db.models import Enrollment, Student

# KAN-76 owns the model and migration for this table.
transcript_terms = table("transcript_terms", column("student_id"), column("term"))


def _scheduled_term(db: Session, student_id: int, today: date) -> str:
    if date(today.year, 2, 6) <= today < date(today.year, 7, 1):
        return f"Fall {today.year - 1}"
    if date(today.year, 7, 1) <= today < date(today.year, 9, 1):
        return f"Spring {today.year}"

    # From September until the next Fall reminder, Summer applies only to enrolled students.
    year = today.year if today >= date(today.year, 9, 1) else today.year - 1
    summer = f"Summer {year}"
    enrolled = db.scalar(
        select(Enrollment.id)
        .where(
            Enrollment.student_id == student_id,
            Enrollment.term == summer,
            Enrollment.status != "withdrawn",
        )
        .limit(1)
    )
    return summer if enrolled is not None else f"Spring {year}"


def transcript_reminder_term(
    db: Session, student: Student, *, today: date | None = None
) -> str | None:
    if student.record_source != "self" or student.curriculum_id is None:
        return None

    if not inspect(db.connection()).has_table(transcript_terms.name):
        return None

    today = today or datetime.now(ZoneInfo("Africa/Cairo")).date()
    term = _scheduled_term(db, student.id, today)
    uploaded = db.scalar(
        select(transcript_terms.c.term).where(
            transcript_terms.c.student_id == student.id, transcript_terms.c.term == term
        )
    )
    return term if uploaded is None else None
