"""Loading two curricula keeps each one's credit hours and prerequisites apart.

The catalogs are built in code: the real ones need confirmed effective dates and Farha's
extraction, while the rule being tested (one course, two curricula) does not. The programs carry
a `Test` name so a developer's seeded database cannot mix its rows into the assertions.
"""

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.db.models import Course, CoursePrerequisite, Curriculum, CurriculumCourse, Program
from scripts.seed import seed as seed_catalog
from scripts.seed import validate as validate_catalog
from scripts.seed import validate_for_seed

FACULTY = "Faculty of Information Technology and Computer Science"
AI = "BSc Test Artificial Intelligence"
CS = "BSc Test Computer Science"
PROGRAMS = (AI, CS)


def catalog(program: str, version: str, courses: list[dict[str, Any]]) -> dict[str, Any]:
    """One small seed file, shaped like `data/catalog/nu-ai-2019.json`."""
    return {
        "faculty": FACULTY,
        "program": {"name": program, "total_credits": 10},
        "curriculum": {"version": version, "effective_from": f"{version}-09-01"},
        "requirements": [{"name": "Core", "min_credits": 10}],
        "courses": courses,
    }


def course(code: str, credits: int) -> dict[str, Any]:
    return {
        "code": code,
        "title": f"{code} title",
        "credits": credits,
        "requirement": "Core",
        "prerequisites": [],
    }


def curriculum_ids(session: Session) -> dict[str, int]:
    rows = session.execute(
        select(Program.name, Curriculum.id)
        .join(Curriculum, Curriculum.program_id == Program.id)
        .where(Program.name.in_(PROGRAMS))
    ).all()
    return dict(rows)


def credits_by_program(session: Session, code: str) -> dict[str, int]:
    rows = session.execute(
        select(Program.name, CurriculumCourse.credits)
        .join(Curriculum, Curriculum.program_id == Program.id)
        .join(CurriculumCourse, CurriculumCourse.curriculum_id == Curriculum.id)
        .join(Course, Course.id == CurriculumCourse.course_id)
        .where(Program.name.in_(PROGRAMS), Course.code == code)
    ).all()
    return dict(rows)


def prerequisites_by_curriculum(session: Session) -> dict[int, list[tuple[str, str]]]:
    target, required = aliased(Course), aliased(Course)
    rows = session.execute(
        select(Curriculum.id, target.code, required.code)
        .join(CoursePrerequisite, CoursePrerequisite.curriculum_id == Curriculum.id)
        .join(target, target.id == CoursePrerequisite.course_id)
        .join(required, required.id == CoursePrerequisite.prerequisite_id)
        .where(Curriculum.id.in_(list(curriculum_ids(session).values())))
        .order_by(Curriculum.id, target.code)
    ).all()
    links: dict[int, list[tuple[str, str]]] = {}
    for curriculum_id, course_code, prerequisite_code in rows:
        links.setdefault(curriculum_id, []).append((course_code, prerequisite_code))
    return links


def two_curricula() -> tuple[dict[str, Any], dict[str, Any]]:
    """The AI 2019 and CS 2017 disagreement from Farha's note, in miniature."""
    ai = catalog(AI, "2019", [course("ENGL 101", 0), course("CSCI 221", 3)])
    cs = catalog(
        CS,
        "2017",
        [course("ENGL 101", 3), course("PHYS 101C", 3), course("CSCI 221", 4)],
    )
    cs["courses"][2]["prerequisites"] = ["PHYS 101C"]
    return ai, cs


def test_each_curriculum_keeps_its_own_credit_hours(db: Session) -> None:
    ai, cs = two_curricula()
    seed_catalog(db, ai)
    seed_catalog(db, cs)

    assert credits_by_program(db, "ENGL 101") == {AI: 0, CS: 3}
    assert credits_by_program(db, "CSCI 221") == {AI: 3, CS: 4}


def test_a_prerequisite_belongs_to_the_curriculum_that_lists_it(db: Session) -> None:
    ai, cs = two_curricula()
    seed_catalog(db, ai)
    seed_catalog(db, cs)

    ids = curriculum_ids(db)
    assert prerequisites_by_curriculum(db) == {ids[CS]: [("CSCI 221", "PHYS 101C")]}


# The database itself refuses a link that points at a course from another curriculum, so a bad
# row cannot be written even if the loader is bypassed.
def test_the_database_rejects_a_link_that_crosses_curricula(db: Session) -> None:
    ai, cs = two_curricula()
    seed_catalog(db, ai)
    seed_catalog(db, cs)

    ids = curriculum_ids(db)
    courses = dict(db.execute(select(Course.code, Course.id)).all())
    db.add(
        CoursePrerequisite(
            curriculum_id=ids[AI],
            course_id=courses["CSCI 221"],
            prerequisite_id=courses["PHYS 101C"],
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


@pytest.mark.parametrize("effective_from", [None, ""])
def test_a_catalog_without_an_effective_date_is_rejected(effective_from: Any) -> None:
    data = catalog(AI, "2019", [course("ENGL 101", 0)])
    data["curriculum"]["effective_from"] = effective_from
    with pytest.raises(ValueError, match="effective_from"):
        validate_for_seed(data)


@pytest.mark.parametrize("credits", [None, -1, "3"])
def test_a_missing_or_negative_credit_value_is_rejected(credits: Any) -> None:
    data = catalog(AI, "2019", [course("ENGL 101", 0)])
    data["courses"][0]["credits"] = credits
    with pytest.raises(ValueError, match="credits"):
        validate_catalog(data)


def test_a_prerequisite_must_come_from_the_same_file() -> None:
    data = catalog(CS, "2017", [course("CSCI 221", 4)])
    data["courses"][0]["prerequisites"] = ["PHYS 101C"]
    with pytest.raises(ValueError, match="unknown prerequisite"):
        validate_catalog(data)
