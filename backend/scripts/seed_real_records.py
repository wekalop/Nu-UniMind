"""Load self-entered student records from a JSON file into PostgreSQL.

The file is supplied outside the repository, so no real student data is committed here. It
describes one program and curriculum version, plus the students who follow it. Records are added
only to accounts that already exist. Re-running skips accounts that already have a record.

    python -m scripts.seed_real_records --file ../path/to/records.json --dry-run
    python -m scripts.seed_real_records --file ../path/to/records.json

The catalog must be seeded first. Existing records are never changed by this loader.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Course,
    Curriculum,
    CurriculumCourse,
    Enrollment,
    Program,
    StudentCredential,
)
from app.db.session import get_sessionmaker
from app.records.schemas import RecordCourse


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
    seen_emails: set[str] = set()
    for record in students:
        if not isinstance(record, dict):
            raise ValueError("Each student must be a JSON object.")

        email = _required_text(record.get("email"), "email").lower()
        if email in seen_emails:
            raise ValueError(f"Duplicate email {email!r}.")
        seen_emails.add(email)

        name = str(record.get("name", "")).strip() or None
        if str(record.get("record_source", "")).strip() != "self":
            raise ValueError(f"{email!r} must be labelled record_source='self'.")

        raw_enrollments = record.get("enrollments")
        if not isinstance(raw_enrollments, list) or not raw_enrollments:
            raise ValueError(f"{email!r} needs a non-empty 'enrollments' list.")

        enrollments: list[dict[str, Any]] = []
        seen_pairs: set[tuple[str, str]] = set()
        for item in raw_enrollments:
            if not isinstance(item, dict):
                raise ValueError(f"{email!r} has an enrollment that is not an object.")
            try:
                course = RecordCourse.model_validate(item)
            except ValidationError as exc:
                detail = exc.errors()[0]["msg"] if exc.errors() else str(exc)
                raise ValueError(f"{email!r} has an invalid enrollment: {detail}") from exc

            pair = (course.code, course.term)
            if pair in seen_pairs:
                raise ValueError(f"{email!r} repeats {course.code!r} in term {course.term!r}.")
            seen_pairs.add(pair)
            enrollments.append(course.model_dump())

        validated.append(
            {
                "email": email,
                "name": name,
                "record_source": "self",
                "enrollments": enrollments,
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
            "Run `python -m scripts.seed` first."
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


# Records are added only to existing accounts. An account that already has a record is left
# untouched, so this loader never overwrites student data.
def load_student_record(
    session: Session, curriculum: Curriculum, record: dict[str, Any]
) -> tuple[bool, int]:
    email = record["email"]
    credentials = session.scalar(select(StudentCredential).where(StudentCredential.email == email))
    if credentials is None:
        raise ValueError(f"No account found for {email!r}. Create the account first.")

    student = credentials.student
    has_record = (
        student.curriculum_id is not None
        or student.record_source is not None
        or session.scalar(select(Enrollment.id).where(Enrollment.student_id == student.id))
        is not None
    )
    if has_record:
        return False, 0

    if student.name is None and record["name"]:
        student.name = record["name"]
    student.curriculum_id = curriculum.id
    student.record_source = "self"
    session.flush()

    for item in record["enrollments"]:
        course = resolve_course(session, curriculum, item["code"])
        session.add(
            Enrollment(
                student_id=student.id,
                course_id=course.id,
                term=item["term"],
                grade=item["grade"],
                status=item["status"],
            )
        )

    return True, len(record["enrollments"])


# Kept separate from the CLI so a test can pass the database fixture directly.
def seed_records(session: Session, data: dict[str, Any], *, dry_run: bool) -> dict[str, int]:
    students = validate_real_records(data)
    curriculum = resolve_curriculum(session, data)
    summary = {"students": 0, "enrollments": 0}

    # Dry-run rolls back only this loader's work, not the caller's session/transaction.
    nested = session.begin_nested()
    try:
        for record in students:
            created, enrollment_count = load_student_record(session, curriculum, record)
            if created:
                summary["students"] += 1
                summary["enrollments"] += enrollment_count
        if dry_run:
            nested.rollback()
        else:
            nested.commit()
    except Exception:
        nested.rollback()
        raise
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
    action = "would be added" if args.dry_run else "added"
    print(f"{mode} self-entered student records from {args.file}")
    for name, count in summary.items():
        print(f"  {name}: {count} rows {action}")


if __name__ == "__main__":
    main()
