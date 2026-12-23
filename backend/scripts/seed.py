"""Load one curriculum's catalog into PostgreSQL from a seed file.

A seed file describes one curriculum: its faculty, program, requirement groups, every course with
its credit hours and prerequisites, and its elective choices. Credit hours, prerequisite links and
elective rules are stored against the curriculum, so two curricula can give the same course
different hours and different choices. Running the script again changes nothing, so it is safe to
run on a database that is already seeded.

    docker compose exec backend python -m scripts.seed
    cd backend && python -m scripts.seed --dry-run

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
    ElectiveGroup,
    ElectiveGroupCourse,
    ElectiveGroupPrefix,
    Faculty,
    Program,
    Requirement,
)
from app.db.session import get_sessionmaker


def validate(catalog: dict[str, Any]) -> None:
    """Check the file's shape, including catalogs extracted but not yet ready to load."""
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

    validate_electives(catalog, known)


def validate_electives(catalog: dict[str, Any], known: set[str]) -> None:
    """Check the optional elective choices, so a broken rule fails before the database sees it."""
    names: set[str] = set()
    for group in catalog.get("elective_choices", []):
        name = group.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("elective group: name is required")
        if name in names:
            raise ValueError(f"elective group {name!r}: listed twice")
        names.add(name)

        credits = group.get("required_credits")
        if not isinstance(credits, int) or isinstance(credits, bool) or credits < 0:
            raise ValueError(f"elective group {name!r}: required_credits must be 0 or more")

        courses = group.get("required_courses")
        if courses is not None and (
            not isinstance(courses, int) or isinstance(courses, bool) or courses < 1
        ):
            raise ValueError(f"elective group {name!r}: required_courses must be 1 or more")

        electives = group.get("course_codes", [])
        compulsory = group.get("compulsory_course_codes", [])
        prefixes = group.get("eligible_course_prefixes", [])
        if not (electives or compulsory or prefixes):
            raise ValueError(f"elective group {name!r}: lists no course and no prefix")

        listed = [*electives, *compulsory]
        repeated = sorted(code for code, times in Counter(listed).items() if times > 1)
        if repeated:
            raise ValueError(f"elective group {name!r}: course listed twice: {', '.join(repeated)}")
        for code in listed:
            if code not in known:
                raise ValueError(f"elective group {name!r}: unknown course {code!r}")

        for prefix in prefixes:
            if not isinstance(prefix, str) or not prefix.isalpha() or not prefix.isupper():
                raise ValueError(
                    f"elective group {name!r}: prefix must be upper-case letters, got {prefix!r}"
                )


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


def validate_for_seed(catalog: dict[str, Any]) -> None:
    """Require a confirmed effective date before a catalog can reach the database.

    Shape checks stay in `validate` so the extractor's tests can check a catalog that still has an
    unconfirmed date. Loading is stricter: a curriculum without a date cannot be identified later.
    """
    validate(catalog)
    if not catalog["curriculum"].get("effective_from"):
        raise ValueError("curriculum.effective_from is required, for example 2019-09-01")


def seed(session: Session, catalog: dict[str, Any]) -> int:
    """Insert whatever the file describes and the database is missing. Returns rows created."""
    validate_for_seed(catalog)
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

    # Elective choices are optional: a file without them describes a complete curriculum.
    for group in catalog.get("elective_choices", []):
        elective, made = get_or_create(
            session,
            ElectiveGroup,
            {
                "required_credits": group["required_credits"],
                "required_courses": group.get("required_courses"),
                "track": group.get("track"),
                "subject_area": group.get("subject_area"),
            },
            curriculum_id=curriculum.id,
            name=group["name"],
        )
        created += made

        # Each row carries the curriculum, so a link can only point at this curriculum's courses.
        links = [(code, "elective") for code in group.get("course_codes", [])]
        links += [(code, "compulsory") for code in group.get("compulsory_course_codes", [])]
        for code, role in links:
            _, made = get_or_create(
                session,
                ElectiveGroupCourse,
                {"role": role},
                elective_group_id=elective.id,
                course_id=courses[code].id,
                curriculum_id=curriculum.id,
            )
            created += made

        # A prefix is the rule itself, so it is stored instead of the courses it matches today.
        for prefix in group.get("eligible_course_prefixes", []):
            _, made = get_or_create(
                session, ElectiveGroupPrefix, elective_group_id=elective.id, prefix=prefix
            )
            created += made

    return created


def print_totals(session: Session) -> None:
    """Show what the catalog tables hold now, so the run is verifiable at a glance."""
    models = (
        Faculty,
        Program,
        Curriculum,
        Requirement,
        Course,
        CurriculumCourse,
        ElectiveGroup,
        ElectiveGroupCourse,
        ElectiveGroupPrefix,
    )
    for model in models:
        total = session.scalar(select(func.count()).select_from(model))
        print(f"  {model.__tablename__:<22} {total}")
    total = session.scalar(select(func.count()).select_from(CoursePrerequisite))
    print(f"  {'course_prerequisites':<22} {total}")


def itcs_catalogs():
    from scripts.extract_catalog import extract_catalog

    # Dates recorded with the source PDFs in docs/database.md.
    for program, older, newer in (("ai", 2019, 2022), ("bi", 2018, 2020), ("cs", 2017, 2021)):
        yield extract_catalog(program, effective_from=date(older, 9, 1))
        yield extract_catalog(program, effective_from=date(newer, 9, 1), specification=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load curriculum catalogs into PostgreSQL")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument(
        "--file",
        type=Path,
        help="seed file to load (default: extract the AI 2019 bylaw)",
    )
    sources.add_argument("--itcs", action="store_true", help="Load all six ITCS curricula")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="check the file and report what it holds without writing anything",
    )
    args = parser.parse_args()

    # This script prints its own summary, so switch off INFO logging while it runs. The engine
    # turns its per-statement log on by itself when DEBUG is set, and only a global switch stops it.
    logging.disable(logging.INFO)

    if args.file:
        catalogs = [json.loads(args.file.read_text(encoding="utf-8"))]
    elif args.itcs:
        catalogs = list(itcs_catalogs())
    else:
        from scripts.extract_catalog import extract_catalog

        catalogs = [extract_catalog("ai")]
    for catalog in catalogs:
        validate(catalog)
        source_name = args.file.name if args.file else Path(catalog["source"]).name
        print(f"{source_name}: {len(catalog['courses'])} courses, catalog is valid")

    if args.dry_run:
        return

    if any(not catalog["curriculum"].get("effective_from") for catalog in catalogs):
        parser.error("The curriculum needs a confirmed effective_from date before seeding.")

    with get_sessionmaker()() as session:
        created = sum(seed(session, catalog) for catalog in catalogs)
        session.commit()
        print(f"rows created: {created}")
        print_totals(session)


if __name__ == "__main__":
    main()
