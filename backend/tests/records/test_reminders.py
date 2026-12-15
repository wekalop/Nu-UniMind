from datetime import date

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.db.models import Enrollment, Student
from app.records.reminders import transcript_reminder_term


def test_reminder_follows_results_calendar_and_confirmed_uploads():
    student = Student(id=1, curriculum_id=1, record_source="self")
    engine = create_engine("sqlite://")
    Enrollment.__table__.create(engine)
    with Session(engine) as db:
        sep = date(2026, 9, 1)
        assert transcript_reminder_term(db, student, today=sep) is None
        db.execute(text("CREATE TABLE transcript_terms (student_id INTEGER, term TEXT)"))
        assert transcript_reminder_term(db, student, today=date(2026, 6, 30)) == "Fall 2025"
        assert transcript_reminder_term(db, student, today=date(2026, 7, 1)) == "Spring 2026"
        assert transcript_reminder_term(db, student, today=sep) == "Spring 2026"

        enrollment = Enrollment(student_id=1, course_id=1, term="Summer 2026", status="withdrawn")
        db.add(enrollment)
        db.flush()
        assert transcript_reminder_term(db, student, today=sep) == "Spring 2026"
        enrollment.status = "completed"
        db.flush()
        assert transcript_reminder_term(db, student, today=date(2026, 8, 31)) == "Spring 2026"
        db.execute(text("INSERT INTO transcript_terms VALUES (2, 'Summer 2026')"))
        assert transcript_reminder_term(db, student, today=sep) == "Summer 2026"
        db.execute(text("INSERT INTO transcript_terms VALUES (1, 'Summer 2026')"))
        assert transcript_reminder_term(db, student, today=sep) is None

        assert transcript_reminder_term(db, student, today=date(2027, 2, 5)) is None
        feb = date(2027, 2, 6)
        assert transcript_reminder_term(db, student, today=feb) == "Fall 2026"
        student.record_source = "sample"
        assert transcript_reminder_term(db, student, today=feb) is None


def test_no_reminder_without_a_curriculum():
    student = Student(id=1, record_source="self")
    with Session(create_engine("sqlite://")) as db:
        assert transcript_reminder_term(db, student) is None
