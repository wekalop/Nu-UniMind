"""Checks for the self-entered student record loader.

The validation tests run without PostgreSQL. The DB tests use the normal
create-savepoint-rollback fixture, so they leave no records behind.
"""

from __future__ import annotations

import copy

import pytest
from sqlalchemy import func, select

from app.db.models import Course, Enrollment, Student, TranscriptTerm
from scripts.seed_real_records import seed_records, validate_real_records


def _record_file() -> dict:
    """A file matching the small catalog fixture in tests/conftest.py."""
    return {
        "program": {"name": "BSc Testing"},
        "curriculum": {"version": "2024"},
        "students": [
            {
                "student_no": "221002446",
                "name": "Test Student",
                "record_source": "self",
                "enrollments": [
                    {
                        "code": "TST 101",
                        "term": "Fall 2024",
                        "status": "completed",
                        "grade": "A",
                        "credits": 3,
                    },
                    {
                        "code": "TST 102",
                        "term": "Spring 2025",
                        "status": "in_progress",
                        "grade": None,
                    },
                ],
                "term_history": [
                    {
                        "term": "Fall 2024",
                        "attempted_credits": 3,
                        "earned_credits": 3,
                        "term_gpa": 4.0,
                        "overall_gpa": 4.0,
                    }
                ],
            }
        ],
    }


def test_real_records_must_be_labelled_self() -> None:
    students = validate_real_records(_record_file())
    assert len(students) == 1
    assert students[0]["student_no"] == "221002446"
    assert students[0]["record_source"] == "self"
    assert students[0]["enrollments"][0]["credits"] == 3.0

    bad = _record_file()
    bad["students"][0]["record_source"] = "sample"
    with pytest.raises(ValueError, match="record_source='self'"):
        validate_real_records(bad)


def test_real_records_reject_duplicate_students_and_bad_grades() -> None:
    duplicate = _record_file()
    duplicate["students"].append(copy.deepcopy(duplicate["students"][0]))
    with pytest.raises(ValueError, match="Duplicate student_no"):
        validate_real_records(duplicate)

    bad_grade = _record_file()
    bad_grade["students"][0]["enrollments"][0]["grade"] = None
    with pytest.raises(ValueError, match="has no grade"):
        validate_real_records(bad_grade)


def test_real_records_loader_inserts_once(db, catalog) -> None:
    data = _record_file()
    first = seed_records(db, data, dry_run=False)
    db.flush()
    assert first == {"students": 1, "enrollments": 2, "term_history": 1}

    student = db.scalar(select(Student).where(Student.student_no == "221002446"))
    assert student is not None
    assert student.name == "Test Student"
    assert student.record_source == "self"
    assert student.curriculum_id == catalog["curriculum"].id

    enrollments = {
        enrollment.course.code: enrollment
        for enrollment in db.scalars(
            select(Enrollment).join(Course).where(Enrollment.student_id == student.id)
        )
    }
    assert set(enrollments) == {"TST 101", "TST 102"}
    assert (enrollments["TST 101"].grade, enrollments["TST 101"].status) == ("A", "completed")
    assert enrollments["TST 101"].reported_credits == 3
    assert (enrollments["TST 102"].grade, enrollments["TST 102"].status) == (
        None,
        "in_progress",
    )

    reports = db.scalars(
        select(TranscriptTerm).where(TranscriptTerm.student_id == student.id)
    ).all()
    assert len(reports) == 1
    assert reports[0].overall_gpa == 4.0

    # A second run leaves the existing self-entered record untouched.
    second = seed_records(db, data, dry_run=False)
    db.flush()
    assert second == {"students": 0, "enrollments": 0, "term_history": 0}
    assert (
        db.scalar(
            select(func.count()).select_from(Student).where(Student.student_no == "221002446")
        )
        == 1
    )


def test_real_records_dry_run_validates_without_writing(db, catalog) -> None:
    before = db.scalar(select(func.count()).select_from(Student))
    summary = seed_records(db, _record_file(), dry_run=True)
    db.flush()
    after = db.scalar(select(func.count()).select_from(Student))

    assert before == 0
    assert after == 0
    assert summary == {"students": 1, "enrollments": 2, "term_history": 1}
