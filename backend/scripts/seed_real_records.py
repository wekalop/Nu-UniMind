"""Load self-entered student records from a JSON file into PostgreSQL.

The file is supplied outside the repository, so no real student data is committed here. It
describes one program and curriculum version, plus the students who follow it. Re-running only
inserts students that do not exist yet, so it is safe to run more than once.

    python -m scripts.seed_real_records --file ../path/to/records.json --dry-run
    python -m scripts.seed_real_records --file ../path/to/records.json

The catalog must be seeded first. Existing students are never changed by this loader.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Course,
    Curriculum,
    CurriculumCourse,
    Enrollment,
    Program,
    Student,
    TranscriptTerm,
)
from app.db.session import get_sessionmaker

ALLOWED_STATUSES = {"completed", "in_progress", "withdrawn"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True, help="self-entered records JSON file")
    parser.add_argument("--dry-run", action="store_true", help="validate without writing")
    return parser.parse_args()


def load_file(path: Path) -> dict[str, Any]:
    data: Any = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Record file must contain a JSON object.")
    return data


def _required_text(value: Any, field: str) -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        raise ValueError(f"{field} is required.")
    return text


def _optional_number(value: Any, field: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a non-negative number.")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be a non-negative number.")
    return number


def _required_number(value: Any, field: str) -> float:
    number = _optional_number(value, field)
    if number is None:
        raise ValueError(f"{field} is required.")
    return number


# Check the file before touching the database. The returned records are normalised copies, so
# callers never depend on the JSON keeping spaces or optional fields in a particular form.
def validate_real_records(data: dict[str, Any]) -> list[dict[str, Any]]:
    program = data.get("program")
    if not isinstance(program, dict):
        raise ValueError("Record file needs a 'program' object.")
    _required_text(program.get("name"), "program.name")

    curriculum = data.get("curriculum")
    if not isinstance(curriculum, dict):
        raise ValueError("Record file needs a 'curriculum' object.")
    _required_text(curriculum.get("version"), "curriculum.version")

    students = data.get("students")
    if not isinstance(students, list) or not students:
        raise ValueError("Record file must contain a non-empty 'students' list.")

    validated: list[dict[str, Any]] = []
    seen_student_nos: set[str] = set()
    for record in students:
        if not isinstance(record, dict):
            raise ValueError("Each student must be a JSON object.")

        student_no = _required_text(record.get("student_no"), "student_no")
        if student_no in seen_student_nos:
            raise ValueError(f"Duplicate student_no {student_no!r}.")
        seen_student_nos.add(student_no)

        name = _required_text(record.get("name"), f"{student_no!r} name")
        if str(record.get("record_source", "")).strip() != "self":
            raise ValueError(f"{student_no!r} must be labelled record_source='self'.")

        raw_enrollments = record.get("enrollments")
        if not isinstance(raw_enrollments, list) or not raw_enrollments:
            raise ValueError(f"{student_no!r} needs a non-empty 'enrollments' list.")

        enrollments: list[dict[str, Any]] = []
        seen_pairs: set[tuple[str, str]] = set()
        for item in raw_enrollments:
            if not isinstance(item, dict):
                raise ValueError(f"{student_no!r} has an enrollment that is not an object.")
            code = _required_text(item.get("code"), f"{student_no!r} enrollment code")
            term = _required_text(item.get("term"), f"{student_no!r} enrollment term")
            status = str(item.get("status", "")).strip()
            grade = item.get("grade")

            pair = (code, term)
            if pair in seen_pairs:
                raise ValueError(f"{student_no!r} repeats {code!r} in term {term!r}.")
            seen_pairs.add(pair)
            if status not in ALLOWED_STATUSES:
                raise ValueError(f"{student_no!r} has invalid status {status!r} for {code!r}.")
            if grade is not None and not isinstance(grade, str):
                raise ValueError(f"{student_no!r} has a non-text grade for {code!r}.")
            if status == "completed" and not grade:
                raise ValueError(f"{student_no!r} completed {code!r} but has no grade.")
            if status != "completed" and grade is not None:
                raise ValueError(f"{student_no!r} {code!r} is not completed but has a grade.")

            enrollments.append(
                {
                    "code": code,
                    "term": term,
                    "status": status,
                    "grade": grade.strip() if grade else None,
                    "credits": _optional_number(
                        item.get("credits"), f"{student_no!r} credits for {code!r}"
                    ),
                }
            )

        raw_history = record.get("term_history", [])
        if not isinstance(raw_history, list):
            raise ValueError(f"{student_no!r} term_history must be a list.")

        term_history: list[dict[str, Any]] = []
        seen_terms: set[str] = set()
        for report in raw_history:
            if not isinstance(report, dict):
                raise ValueError(f"{student_no!r} has a term report that is not an object.")
            term = _required_text(report.get("term"), f"{student_no!r} term report name")
            if term in seen_terms:
                raise ValueError(f"{student_no!r} repeats term {term!r}.")
            seen_terms.add(term)
            term_history.append(
                {
                    "term": term,
                    "attempted_credits": _required_number(
                        report.get("attempted_credits"), f"{student_no!r} attempted_credits"
                    ),
                    "earned_credits": _required_number(
                        report.get("earned_credits"), f"{student_no!r} earned_credits"
                    ),
                    "term_gpa": _required_number(
                        report.get("term_gpa"), f"{student_no!r} term_gpa"
                    ),
                    "overall_gpa": _required_number(
                        report.get("overall_gpa"), f"{student_no!r} overall_gpa"
                    ),
                }
            )

        validated.append(
            {
                "student_no": student_no,
                "name": name,
                "record_source": "self",
                "enrollments": enrollments,
                "term_history": term_history,
            }
        )

    return validated


def resolve_curriculum(session: Session, data: dict[str, Any]) -> Curriculum:
    program_name = str(data["program"]["name"]).strip()
    version = str(data["curriculum"]["version"]).strip()
    curriculum = session.scalar(
        select(Curriculum)
        .join(Program)
        .where(Program.name == program_name, Curriculum.version == version)
    )
    if curriculum is None:
        raise ValueError(
            f"Curriculum not found for {program_name!r} {version!r}. "
            "Run `python -m scripts.seed --itcs` first."
        )
    return curriculum


def resolve_course(session: Session, curriculum: Curriculum, code: str) -> Course:
    course = session.scalar(
        select(Course)
        .join(CurriculumCourse, CurriculumCourse.course_id == Course.id)
        .where(CurriculumCourse.curriculum_id == curriculum.id, Course.code == code)
    )
    if course is None:
        raise ValueError(f"Unknown course {code!r} in curriculum {curriculum.version!r}.")
    return course


# Match on student_no and create only. An existing student may have been edited through the API,
# so this loader never overwrites their record.
def ensure_student(
    session: Session, curriculum: Curriculum, record: dict[str, Any]
) -> tuple[bool, int, int]:
    student_no = record["student_no"]
    if session.scalar(select(Student).where(Student.student_no == student_no)) is not None:
        return False, 0, 0

    student = Student(
        student_no=student_no,
        name=record["name"],
        curriculum=curriculum,
        record_source="self",
    )
    session.add(student)
    session.flush()  # gives student.id for the dependent rows

    for item in record["enrollments"]:
        course = resolve_course(session, curriculum, item["code"])
        session.add(
            Enrollment(
                student_id=student.id,
                course_id=course.id,
                term=item["term"],
                grade=item["grade"],
                status=item["status"],
                reported_credits=item["credits"],
            )
        )

    for report in record["term_history"]:
        session.add(TranscriptTerm(student_id=student.id, **report))

    return True, len(record["enrollments"]), len(record["term_history"])


# Kept separate from the CLI so a test can pass the database fixture directly.
def seed_records(session: Session, data: dict[str, Any], *, dry_run: bool) -> dict[str, int]:
    students = validate_real_records(data)
    curriculum = resolve_curriculum(session, data)
    summary = {"students": 0, "enrollments": 0, "term_history": 0}

    for record in students:
        created, enrollment_count, term_count = ensure_student(session, curriculum, record)
        if created:
            summary["students"] += 1
            summary["enrollments"] += enrollment_count
            summary["term_history"] += term_count

    if dry_run:
        session.rollback()
    return summary


def seed(path: Path, dry_run: bool) -> dict[str, int]:
    data = load_file(path)
    with get_sessionmaker()() as session:
        summary = seed_records(session, data, dry_run=dry_run)
        if not dry_run:
            session.commit()
    return summary


def main() -> None:
    args = parse_args()
    logging.disable(logging.INFO)
    summary = seed(args.file, args.dry_run)
    mode = "validated (dry run)" if args.dry_run else "seeded"
    action = "would be created" if args.dry_run else "created"
    print(f"{mode} self-entered student records from {args.file}")
    for name, count in summary.items():
        print(f"  {name}: {count} rows {action}")


if __name__ == "__main__":
    main()
