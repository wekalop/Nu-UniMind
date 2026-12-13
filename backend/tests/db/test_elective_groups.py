"""Elective rules belong to one curriculum and accept only that curriculum's courses.

The catalogs are built in code: the real ones are generated from the PDFs and are not committed,
while the rules being tested (one group per choice, a shared track course, a prefix rule) do not
need the whole bylaw. Programs carry a `Test` name so a developer's seeded database cannot mix its
rows into the assertions.
"""

from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    Course,
    Curriculum,
    ElectiveGroup,
    ElectiveGroupCourse,
    ElectiveGroupPrefix,
    Program,
)
from scripts.seed import seed as seed_catalog
from scripts.seed import validate as validate_catalog

FACULTY = "Faculty of Information Technology and Computer Science"
COURSES = [
    {"code": "CSCI 101", "title": "Introduction to Computing", "credits": 3},
    {"code": "HUMA 101", "title": "Humanities", "credits": 2},
    {"code": "CSCI 451", "title": "Media studio", "credits": 3},
    {"code": "CSCI 461", "title": "Big data studio", "credits": 3},
]


def catalog(
    program: str,
    version: str = "2019",
    electives: list[dict[str, Any]] | None = None,
    courses: list[dict[str, Any]] | None = None,
):
    """One small seed file, shaped like Farha's generated catalogs."""
    return {
        "faculty": FACULTY,
        "program": {"name": program, "total_credits": 11},
        "curriculum": {"version": version, "effective_from": "2019-09-01"},
        "requirements": [{"name": "Core", "min_credits": 11}],
        "courses": [
            {**entry, "requirement": "Core", "prerequisites": []} for entry in courses or COURSES
        ],
        "elective_choices": electives or [],
    }


def curriculum_id(session: Session, program: str, version: str = "2019") -> int:
    curriculum = session.scalar(
        select(Curriculum.id)
        .join(Program, Program.id == Curriculum.program_id)
        .where(Program.name == program, Curriculum.version == version)
    )
    assert curriculum is not None
    return curriculum


def groups_of(session: Session, program: str, version: str = "2019") -> dict[str, ElectiveGroup]:
    rows = session.scalars(
        select(ElectiveGroup).where(
            ElectiveGroup.curriculum_id == curriculum_id(session, program, version)
        )
    )
    return {row.name: row for row in rows}


def test_a_group_stores_its_limits_and_its_track(db: Session) -> None:
    program = "BSc Test Elective Limits"
    seed_catalog(
        db,
        catalog(
            program,
            electives=[
                {"name": "Humanities", "required_credits": 2, "course_codes": ["HUMA 101"]},
                {
                    "name": "Computing",
                    "required_credits": 6,
                    "required_courses": 2,
                    "course_codes": ["CSCI 101"],
                    "track": "General",
                    "subject_area": "Applied Computing Sciences",
                },
            ],
        ),
    )

    groups = groups_of(db, program)
    assert set(groups) == {"Humanities", "Computing"}
    assert groups["Humanities"].required_credits == 2
    assert groups["Humanities"].required_courses is None
    assert groups["Computing"].required_credits == 6
    assert groups["Computing"].required_courses == 2
    assert groups["Computing"].track == "General"
    assert groups["Computing"].subject_area == "Applied Computing Sciences"


def test_a_group_keeps_compulsory_courses_and_may_share_one_with_another_group(
    db: Session,
) -> None:
    program = "BSc Test Elective Tracks"
    group = {
        "name": "Media",
        "required_credits": 3,
        "course_codes": ["CSCI 451"],
        "compulsory_course_codes": ["CSCI 461"],
        "track": "Media Informatics",
    }
    seed_catalog(db, catalog(program, electives=[group, {**group, "name": "Big Data"}]))

    rows = db.execute(
        select(ElectiveGroup.name, Course.code, ElectiveGroupCourse.role)
        .join(ElectiveGroupCourse, ElectiveGroupCourse.elective_group_id == ElectiveGroup.id)
        .join(Course, Course.id == ElectiveGroupCourse.course_id)
        .where(ElectiveGroup.curriculum_id == curriculum_id(db, program))
        .order_by(ElectiveGroup.name, Course.code)
    ).all()
    assert rows == [
        ("Big Data", "CSCI 451", "elective"),
        ("Big Data", "CSCI 461", "compulsory"),
        ("Media", "CSCI 451", "elective"),
        ("Media", "CSCI 461", "compulsory"),
    ]


def test_a_prefix_rule_is_stored_as_the_prefix(db: Session) -> None:
    program = "BSc Test Elective Prefix"
    seed_catalog(
        db,
        catalog(
            program,
            electives=[
                {
                    "name": "General Knowledge",
                    "required_credits": 2,
                    "eligible_course_prefixes": ["HUMA", "SSCI"],
                }
            ],
        ),
    )

    group = groups_of(db, program)["General Knowledge"]
    prefixes = db.scalars(
        select(ElectiveGroupPrefix.prefix).where(ElectiveGroupPrefix.elective_group_id == group.id)
    ).all()
    assert sorted(prefixes) == ["HUMA", "SSCI"]
    linked = db.scalar(
        select(func.count())
        .select_from(ElectiveGroupCourse)
        .where(ElectiveGroupCourse.elective_group_id == group.id)
    )
    assert linked == 0


# The database itself refuses a course from another curriculum, so a bad row cannot be written even
# if the loader is bypassed.
def test_the_database_rejects_a_course_from_another_curriculum(db: Session) -> None:
    program = "BSc Test Elective Crossing"
    seed_catalog(
        db,
        catalog(
            program,
            "2019",
            electives=[{"name": "Choice", "required_credits": 3, "course_codes": ["CSCI 101"]}],
            courses=[COURSES[0]],
        ),
    )
    seed_catalog(db, catalog(program, "2020", courses=[COURSES[1]]))

    group = groups_of(db, program)["Choice"]
    humanities = db.scalar(select(Course.id).where(Course.code == "HUMA 101"))
    db.add(
        ElectiveGroupCourse(
            elective_group_id=group.id,
            course_id=humanities,
            curriculum_id=curriculum_id(db, program),
            role="elective",
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_loading_the_same_file_twice_creates_nothing(db: Session) -> None:
    data = catalog(
        "BSc Test Elective Twice",
        electives=[{"name": "Choice", "required_credits": 3, "course_codes": ["CSCI 101"]}],
    )
    seed_catalog(db, data)
    assert seed_catalog(db, data) == 0


def test_a_file_without_elective_choices_is_complete(db: Session) -> None:
    program = "BSc Test Elective None"
    data = catalog(program)
    data.pop("elective_choices")
    seed_catalog(db, data)

    stored = db.scalar(
        select(func.count())
        .select_from(ElectiveGroup)
        .where(ElectiveGroup.curriculum_id == curriculum_id(db, program))
    )
    assert stored == 0


@pytest.mark.parametrize(
    ("group", "message"),
    [
        ({"required_credits": 3, "course_codes": ["CSCI 101"]}, "name is required"),
        ({"name": "Choice", "course_codes": ["CSCI 101"]}, "required_credits"),
        (
            {"name": "Choice", "required_credits": -1, "course_codes": ["CSCI 101"]},
            "required_credits",
        ),
        (
            {"name": "Choice", "required_credits": 3, "required_courses": 0},
            "required_courses",
        ),
        ({"name": "Choice", "required_credits": 3}, "no course and no prefix"),
        (
            {"name": "Choice", "required_credits": 3, "course_codes": ["CSCI 101", "CSCI 101"]},
            "listed twice",
        ),
        (
            {
                "name": "Choice",
                "required_credits": 3,
                "course_codes": ["CSCI 101"],
                "compulsory_course_codes": ["CSCI 101"],
            },
            "listed twice",
        ),
        (
            {"name": "Choice", "required_credits": 3, "course_codes": ["CSCI 999"]},
            "unknown course",
        ),
        (
            {"name": "Choice", "required_credits": 3, "eligible_course_prefixes": ["hum"]},
            "prefix must be upper-case",
        ),
    ],
)
def test_a_broken_elective_rule_is_rejected(group: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        validate_catalog(catalog("BSc Test Elective Broken", electives=[group]))


def test_two_groups_with_one_name_are_rejected() -> None:
    group = {"name": "Choice", "required_credits": 3, "course_codes": ["CSCI 101"]}
    with pytest.raises(ValueError, match="listed twice"):
        validate_catalog(catalog("BSc Test Elective Duplicate", electives=[group, group]))
