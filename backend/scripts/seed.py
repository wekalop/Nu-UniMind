"""Load one curriculum's catalog into PostgreSQL from a seed file.

A seed file describes one curriculum: its faculty, program, requirement groups, and every course
with its credit hours and prerequisites. Credit hours and prerequisite links are stored against
the curriculum, so two curricula can give the same course different hours. Running the script
again changes nothing, so it is safe to run on a database that is already seeded.

    docker compose exec backend python -m scripts.seed
    cd backend && python -m scripts.seed --file ../data/catalog/nu-ai-2019.json --dry-run

Scripts reuse `app.core.config` and `app.db.session`; they never read environment variables.
"""

import argparse
import json
import logging
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Course,
    CoursePrerequisite,
    Curriculum,
    CurriculumCourse,
    Faculty,
    Program,
    Requirement,
)
from app.db.session import get_sessionmaker

# Repository root in a source checkout, /data in the backend container (compose mounts ./data).
DEFAULT_FILE = Path(__file__).resolve().parents[2] / "data/catalog/nu-ai-2019.json"


def validate(catalog: dict[str, Any]) -> None:
    """Fail before touching the database when the file points at something it does not define."""
    # A curriculum is identified by its program and version; the date says which intake it applies
    # to, and two versions of one program are told apart by it, so a file without one cannot load.
    if not catalog["curriculum"].get("effective_from"):
        raise ValueError("curriculum.effective_from is required, for example 2019-09-01")

    groups = {group["name"] for group in catalog["requirements"]}
    codes = [entry["code"] for entry in catalog["courses"]]

    duplicated = sorted(code for code, times in Counter(codes).items() if times > 1)
    if duplicated:
        raise ValueError(f"course listed twice: {', '.join(duplicated)}")

    known = set(codes)
    for entry in catalog["courses"]:
        if entry["requirement"] not in groups:
            raise ValueError(f"{entry['code']}: unknown requirement {entry['requirement']!r}")
        credits = entry.get("credits")
        if not isinstance(credits, int) or isinstance(credits, bool) or credits < 0:
            raise ValueError(f"{entry['code']}: credits must be a whole number, 0 or more")
        for code in entry.get("prerequisites", []):
            if code not in known:
                raise ValueError(f"{entry['code']}: unknown prerequisite {code!r}")


def get_or_create(
    session: Session,
    model: type[Any],
    defaults: dict[str, Any] | None = None,
    **keys: Any,
) -> tuple[Any, int]:
    """Return the row matching `keys`, creating it from `defaults` when it is missing.

    The second value is 1 when a row was created and 0 when it already existed, so the caller can
    report what the run actually changed.
    """
    row = session.scalar(select(model).filter_by(**keys))
    if row is not None:
        return row, 0

    row = model(**keys, **(defaults or {}))
    session.add(row)
    session.flush()
    return row, 1


def seed(session: Session, catalog: dict[str, Any]) -> int:
    """Insert whatever the file describes and the database is missing. Returns rows created."""
    created = 0

    faculty, made = get_or_create(session, Faculty, name=catalog["faculty"])
    created += made

    program_data = catalog["program"]
    program, made = get_or_create(
        session,
        Program,
        {"total_credits": program_data["total_credits"]},
        faculty_id=faculty.id,
        name=program_data["name"],
    )
    created += made

    curriculum_data = catalog["curriculum"]
    curriculum, made = get_or_create(
        session,
        Curriculum,
        {"effective_from": date.fromisoformat(curriculum_data["effective_from"])},
        program_id=program.id,
        version=curriculum_data["version"],
    )
    created += made

    groups: dict[str, Requirement] = {}
    for group in catalog["requirements"]:
        requirement, made = get_or_create(
            session,
            Requirement,
            {"min_credits": group["min_credits"]},
            curriculum_id=curriculum.id,
            name=group["name"],
        )
        groups[group["name"]] = requirement
        created += made

    # Courses first, so every prerequisite exists before the second pass links them.
    courses: dict[str, Course] = {}
    for entry in catalog["courses"]:
        course, made = get_or_create(session, Course, {"title": entry["title"]}, code=entry["code"])
        courses[entry["code"]] = course
        created += made

        _, made = get_or_create(
            session,
            CurriculumCourse,
            {"requirement_id": groups[entry["requirement"]].id, "credits": entry["credits"]},
            curriculum_id=curriculum.id,
            course_id=course.id,
        )
        created += made

    # A link carries the curriculum too, so it can never point outside the file being loaded.
    for entry in catalog["courses"]:
        for code in entry.get("prerequisites", []):
            _, made = get_or_create(
                session,
                CoursePrerequisite,
                curriculum_id=curriculum.id,
                course_id=courses[entry["code"]].id,
                prerequisite_id=courses[code].id,
            )
            created += made

    return created


def print_totals(session: Session) -> None:
    """Show what the catalog tables hold now, so the run is verifiable at a glance."""
    models = (Faculty, Program, Curriculum, Requirement, Course, CurriculumCourse)
    for model in models:
        total = session.scalar(select(func.count()).select_from(model))
        print(f"  {model.__tablename__:<22} {total}")
    total = session.scalar(select(func.count()).select_from(CoursePrerequisite))
    print(f"  {'course_prerequisites':<22} {total}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Load one curriculum's catalog into PostgreSQL")
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FILE,
        help=f"seed file to load (default: {DEFAULT_FILE})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="check the file and report what it holds without writing anything",
    )
    args = parser.parse_args()

    # This script prints its own summary, so switch off INFO logging while it runs. The engine
    # turns its per-statement log on by itself when DEBUG is set, and only a global switch stops it.
    logging.disable(logging.INFO)

    catalog = json.loads(args.file.read_text(encoding="utf-8"))
    validate(catalog)
    print(f"{args.file.name}: {len(catalog['courses'])} courses, file is valid")

    if args.dry_run:
        return

    with get_sessionmaker()() as session:
        created = seed(session, catalog)
        session.commit()
        print(f"rows created: {created}")
        print_totals(session)


if __name__ == "__main__":
    main()
