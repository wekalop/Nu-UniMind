"""Load the synthetic sample students from a JSON file into PostgreSQL.

The file lives in `data/synthetic/` and describes three clearly labelled sample
students (on track, missing a prerequisite, close to graduating). Re-running
only inserts what is missing, so it is safe to run more than once.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Course, Curriculum, CurriculumCourse, Enrollment, Program, Student
from app.db.session import get_sessionmaker

# Same demo scope as the catalog seed: BSc AI 2019.
DEFAULT_SAMPLES_FILE = Path(__file__).resolve().parents[2] / "data/synthetic/sample-students.json"
ALLOWED_STATUSES = {"completed", "in_progress", "withdrawn"}


# A CLI so the same loader can target a different file or just check one.
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_SAMPLES_FILE, help="samples JSON file")
    parser.add_argument("--dry-run", action="store_true", help="validate the file without writing")
    return parser.parse_args()


# Read the JSON file. A broken file should fail loudly, not half-load sample data.
def load_file(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


# Check the file shape before touching the database so bad data fails clearly.
def validate_samples(data: dict[str, Any]) -> list[dict[str, Any]]:
    students = data.get("students")
    if not isinstance(students, list) or not students:
        raise ValueError("Sample file must contain a non-empty 'students' list.")

    seen_student_nos: set[str] = set()
    for record in students:
        student_no = str(record.get("student_no", "")).strip()
        if not student_no:
            raise ValueError("Each sample student needs a student_no.")
        if student_no in seen_student_nos:
            raise ValueError(f"Duplicate sample student_no {student_no!r}.")
        seen_student_nos.add(student_no)

        if str(record.get("record_source", "sample")).strip() != "sample":
            raise ValueError(f"{student_no!r} must be labelled record_source='sample'.")

        seen_pairs: set[tuple[str, str]] = set()
        for item in record.get("enrollments", []):
            code = str(item.get("code", "")).strip()
            term = str(item.get("term", "")).strip()
            status = str(item.get("status", "")).strip()
            grade = item.get("grade")
            if not code or not term:
                raise ValueError(f"{student_no!r} has an enrollment missing code or term.")
            pair = (code, term)
            if pair in seen_pairs:
                raise ValueError(f"{student_no!r} repeats {code!r} in term {term!r}.")
            seen_pairs.add(pair)
            if status not in ALLOWED_STATUSES:
                raise ValueError(f"{student_no!r} has invalid status {status!r} for {code!r}.")
            if status in {"completed", "withdrawn"} and grade is None:
                raise ValueError(
                    f"{student_no!r} completed/withdrawn course {code!r} needs a grade."
                )
            if status == "in_progress" and grade is not None:
                raise ValueError(
                    f"{student_no!r} in-progress course {code!r} must not have a grade."
                )

    return students


# Find the curriculum the samples belong to; the catalog must be seeded first.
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


# Resolve a course code to the course row in this curriculum.
def resolve_course(session: Session, curriculum: Curriculum, code: str) -> Course:
    course = session.scalar(
        select(Course)
        .join(CurriculumCourse, CurriculumCourse.course_id == Course.id)
        .where(CurriculumCourse.curriculum_id == curriculum.id, Course.code == code)
    )
    if course is None:
        raise ValueError(f"Unknown course {code!r} in curriculum {curriculum.version!r}.")
    return course


# Insert one sample student and its enrollments if the student does not exist yet.
# Matching on student_no keeps the loader safe to re-run. Existing students are left
# untouched (create-only) so the loader never overwrites real or edited records.
def ensure_student(
    session: Session, curriculum: Curriculum, record: dict[str, Any]
) -> tuple[bool, int]:
    student_no = str(record["student_no"]).strip()
    existing = session.scalar(select(Student).where(Student.student_no == student_no))
    if existing is not None:
        return False, 0

    student = Student(
        student_no=student_no,
        name=str(record["name"]).strip(),
        curriculum=curriculum,
        record_source=str(record.get("record_source", "sample")).strip(),
    )
    session.add(student)
    session.flush()  # gives student.id for the enrollment rows

    created_enrollments = 0
    for item in record.get("enrollments", []):
        code = str(item["code"]).strip()
        course = resolve_course(session, curriculum, code)
        session.add(
            Enrollment(
                student_id=student.id,
                course_id=course.id,
                term=str(item["term"]).strip(),
                grade=item.get("grade"),
                status=str(item["status"]).strip(),
            )
        )
        created_enrollments += 1

    return True, created_enrollments


# Load the file, then either report it (dry run) or commit the missing rows.
def seed(path: Path, dry_run: bool) -> dict[str, int]:
    data = load_file(path)
    students = validate_samples(data)

    with get_sessionmaker()() as session:
        curriculum = resolve_curriculum(session, data)
        summary = {"students": 0, "enrollments": 0}

        for record in students:
            created, enrollment_count = ensure_student(session, curriculum, record)
            if created:
                summary["students"] += 1
                summary["enrollments"] += enrollment_count

        if dry_run:
            session.rollback()
        else:
            session.commit()

    return summary


# Run from the command line: python -m scripts.seed_samples
def main() -> None:
    args = parse_args()
    logging.disable(logging.INFO)
    summary = seed(args.file, args.dry_run)
    mode = "validated (dry run)" if args.dry_run else "seeded"
    action = "would be created" if args.dry_run else "created"
    print(f"{mode} sample students from {args.file}")
    for name, count in summary.items():
        print(f"  {name}: {count} rows {action}")


if __name__ == "__main__":
    main()
