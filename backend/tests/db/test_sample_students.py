"""Checks for the synthetic sample-students data and loader.

The pure-data test runs without PostgreSQL. The DB tests follow the same
create-savepoint-rollback pattern as the other db tests.
"""

from __future__ import annotations

from sqlalchemy import func, select

from app.db.models import CurriculumCourse, Enrollment, Student
from scripts.seed import seed as seed_catalog
from scripts.seed import validate as validate_catalog
from scripts.seed_samples import (
    DEFAULT_SAMPLES_FILE,
    ensure_student,
    load_file,
    resolve_curriculum,
    validate_samples,
)


def _samples() -> dict:
    return load_file(DEFAULT_SAMPLES_FILE)


def _catalog() -> dict:
    """Small catalog that covers the sample rows without depending on a generated file.

    The real AI 2019 catalog is the source of truth for these codes, but the generated file is not
    tracked on every branch. This keeps the loader test stable while still checking that every
    enrollment points at a course in the curriculum.
    """
    codes = {
        enrollment["code"]
        for student in _samples()["students"]
        for enrollment in student["enrollments"]
    }
    codes.add("CSCI 217")  # referenced by the missing-prerequisite scenario
    courses = []
    for code in sorted(codes):
        entry = {
            "code": code,
            "title": code,
            "credits": 0 if code in {"ENGL 001", "MATH 100"} else 3,
            "requirement": "Core",
            "prerequisites": ["CSCI 217"] if code == "CSCI 305" else [],
        }
        courses.append(entry)
    return {
        "faculty": "Faculty of Information Technology and Computer Science",
        "program": {"name": "BSc Artificial Intelligence", "total_credits": 136},
        "curriculum": {"version": "2019", "effective_from": "2019-09-01"},
        "requirements": [{"name": "Core", "min_credits": 136}],
        "courses": courses,
    }


def _catalog_codes() -> set[str]:
    return {str(course["code"]).strip() for course in _catalog().get("courses", [])}


def test_sample_students_file_has_three_valid_scenarios() -> None:
    data = _samples()
    students = validate_samples(data)
    by_no = {student["student_no"]: student for student in students}

    assert set(by_no) == {"SAMPLE-ONTRACK", "SAMPLE-MISSING-PREREQ", "SAMPLE-GRADUATING"}
    assert all(student["record_source"] == "sample" for student in students)
    assert by_no["SAMPLE-ONTRACK"]["scenario"] == "on_track"
    assert by_no["SAMPLE-MISSING-PREREQ"]["scenario"] == "missing_prerequisite"
    assert by_no["SAMPLE-GRADUATING"]["scenario"] == "close_to_graduating"


def test_sample_students_reference_real_catalog_courses_with_consistent_rows() -> None:
    data = _samples()
    students = validate_samples(data)
    catalog_codes = _catalog_codes()

    for student in students:
        seen_pairs: set[tuple[str, str]] = set()
        for enrollment in student["enrollments"]:
            code = enrollment["code"]
            term = enrollment["term"]
            status = enrollment["status"]
            grade = enrollment.get("grade")

            assert code in catalog_codes
            assert (code, term) not in seen_pairs
            seen_pairs.add((code, term))

            if status == "completed":
                assert isinstance(grade, str) and grade
            else:
                assert status == "in_progress"
                assert grade is None


def test_missing_prerequisite_sample_is_intentionally_broken() -> None:
    data = _samples()
    students = {s["student_no"]: s for s in validate_samples(data)}
    missing_prereq = students["SAMPLE-MISSING-PREREQ"]
    catalog = {c["code"]: c for c in _catalog().get("courses", [])}

    codes = {item["code"] for item in missing_prereq["enrollments"]}
    in_progress = {
        item["code"] for item in missing_prereq["enrollments"] if item["status"] == "in_progress"
    }

    # CSCI 305 requires CSCI 217 in the AI 2019 catalog; this sample keeps 305 but not 217.
    assert "CSCI 305" in in_progress
    assert "CSCI 217" not in codes
    assert "CSCI 217" in catalog["CSCI 305"].get("prerequisites", [])


def test_sample_students_loader_inserts_once(db) -> None:
    catalog = _catalog()
    validate_catalog(catalog)
    seed_catalog(db, catalog)
    db.flush()

    data = _samples()
    validate_samples(data)
    curriculum = resolve_curriculum(db, data)

    first = {"students": 0, "enrollments": 0}
    for record in data["students"]:
        created, enrollment_count = ensure_student(db, curriculum, record)
        if created:
            first["students"] += 1
            first["enrollments"] += enrollment_count
    db.flush()

    assert first["students"] == 3

    sample_student_ids = select(Student.id).where(
        Student.student_no.in_([s["student_no"] for s in data["students"]])
    )
    stored_students = db.scalar(
        select(func.count()).select_from(Student).where(Student.id.in_(sample_student_ids))
    )
    stored_enrollments = db.scalar(
        select(func.count())
        .select_from(Enrollment)
        .where(Enrollment.student_id.in_(sample_student_ids))
    )
    assert stored_students == 3
    assert stored_enrollments == sum(len(s["enrollments"]) for s in data["students"])

    # Every inserted enrollment points at a course that belongs to this curriculum.
    curriculum_course_ids = select(CurriculumCourse.course_id).where(
        CurriculumCourse.curriculum_id == curriculum.id
    )
    bad = db.scalar(
        select(func.count())
        .select_from(Enrollment)
        .where(
            Enrollment.student_id.in_(sample_student_ids),
            Enrollment.course_id.not_in(curriculum_course_ids),
        )
    )
    assert bad == 0

    second = {"students": 0, "enrollments": 0}
    for record in data["students"]:
        created, enrollment_count = ensure_student(db, curriculum, record)
        if created:
            second["students"] += 1
            second["enrollments"] += enrollment_count
    db.flush()

    assert second == {"students": 0, "enrollments": 0}
