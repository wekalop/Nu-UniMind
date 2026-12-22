"""Checks for the self-entered student record loader.

The validation tests run without PostgreSQL. The DB tests use the normal
create-savepoint-rollback fixture, so they leave no records behind.
"""

from __future__ import annotations

import copy

import pytest
from sqlalchemy import func, select

from app.db.models import Course, Enrollment, Student, StudentCredential
from scripts.seed_real_records import seed_records, validate_real_records


def _record_file() -> dict:
    """A file matching the small catalog fixture in tests/conftest.py."""
    return {
        "program": {"name": "BSc Testing"},
        "curriculum": {"version": "2024"},
        "students": [
            {
                "email": "student1@nu.edu.eg",
                "name": "Test Student",
                "record_source": "self",
                "enrollments": [
                    {
                        "code": "TST 101",
                        "term": "Fall 2024",
                        "status": "completed",
                        "grade": "A",
                    },
                    {
                        "code": "TST 102",
                        "term": "Spring 2025",
                        "status": "in_progress",
                        "grade": None,
                    },
                ],
            }
        ],
    }


def _make_account(db, *, email: str = "student1@nu.edu.eg", name: str | None = None) -> Student:
    student = Student(name=name)
    student.credentials = StudentCredential(email=email, password_hash="not-a-real-hash")
    db.add(student)
    db.flush()
    return student


def test_real_records_must_be_labelled_self() -> None:
    students = validate_real_records(_record_file())
    assert len(students) == 1
    assert students[0]["email"] == "student1@nu.edu.eg"
    assert students[0]["record_source"] == "self"
    assert students[0]["enrollments"][0]["grade"] == "A"

    bad = _record_file()
    bad["students"][0]["record_source"] = "sample"
    with pytest.raises(ValueError, match="record_source='self'"):
        validate_real_records(bad)


def test_real_records_reject_duplicate_students_and_bad_grades() -> None:
    duplicate = _record_file()
    duplicate["students"].append(copy.deepcopy(duplicate["students"][0]))
    with pytest.raises(ValueError, match="Duplicate email"):
        validate_real_records(duplicate)

    bad_grade = _record_file()
    bad_grade["students"][0]["enrollments"][0]["grade"] = "X"
    with pytest.raises(ValueError, match="invalid enrollment"):
        validate_real_records(bad_grade)


def test_real_records_reject_invalid_term() -> None:
    bad_term = _record_file()
    bad_term["students"][0]["enrollments"][0]["term"] = "Fall2024"
    with pytest.raises(ValueError, match="invalid enrollment"):
        validate_real_records(bad_term)


def test_real_records_loader_adds_record_to_existing_account_once(db, catalog) -> None:
    account = _make_account(db)
    data = _record_file()

    first = seed_records(db, data, dry_run=False)
    db.flush()
    assert first == {"students": 1, "enrollments": 2}

    student = db.scalar(
        select(Student)
        .join(StudentCredential)
        .where(StudentCredential.email == "student1@nu.edu.eg")
    )
    assert student is not None
    assert student.id == account.id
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
    assert (enrollments["TST 102"].grade, enrollments["TST 102"].status) == (
        None,
        "in_progress",
    )

    # A second run leaves the existing self-entered record untouched.
    second = seed_records(db, data, dry_run=False)
    db.flush()
    assert second == {"students": 0, "enrollments": 0}
    assert (
        db.scalar(
            select(func.count())
            .select_from(Student)
            .join(StudentCredential)
            .where(StudentCredential.email == "student1@nu.edu.eg")
        )
        == 1
    )


def test_real_records_loader_requires_existing_account(db, catalog) -> None:
    with pytest.raises(ValueError, match="No account found"):
        seed_records(db, _record_file(), dry_run=False)


def test_real_records_dry_run_validates_without_writing(db, catalog) -> None:
    account = _make_account(db)
    before = db.scalar(
        select(func.count()).select_from(Enrollment).where(Enrollment.student_id == account.id)
    )

    summary = seed_records(db, _record_file(), dry_run=True)
    db.flush()

    after = db.scalar(
        select(func.count()).select_from(Enrollment).where(Enrollment.student_id == account.id)
    )
    account_after = db.scalar(
        select(Student)
        .join(StudentCredential)
        .where(StudentCredential.email == "student1@nu.edu.eg")
    )
    assert before == 0
    assert after == 0
    assert account_after is not None
    assert account_after.curriculum_id is None
    assert account_after.record_source is None
    assert summary == {"students": 1, "enrollments": 2}
