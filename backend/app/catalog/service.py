"""Catalog logic: faculties, their majors and the courses of each curriculum, read from PostgreSQL.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog.schemas import Course, Faculty, Program
from app.core.errors import NotFoundError
from app.db import models


# Every faculty, sorted by name.
def list_faculties(db: Session) -> list[Faculty]:
    rows = db.scalars(select(models.Faculty).order_by(models.Faculty.name))
    return [Faculty(id=row.id, name=row.name) for row in rows]


# The majors of one faculty, each with the curriculum versions it has.
def list_programs(db: Session, faculty_id: int) -> list[Program]:
    if db.get(models.Faculty, faculty_id) is None:
        raise NotFoundError("Faculty not found")
    programs = db.scalars(
        select(models.Program)
        .where(models.Program.faculty_id == faculty_id)
        .order_by(models.Program.name)
    ).all()
    versions: dict[int, list[str]] = {program.id: [] for program in programs}
    for program_id, version in db.execute(
        select(models.Curriculum.program_id, models.Curriculum.version)
        .where(models.Curriculum.program_id.in_(versions))
        .order_by(models.Curriculum.version.desc())
    ):
        versions[program_id].append(version)
    return [
        Program(
            id=program.id,
            name=program.name,
            total_credits=program.total_credits,
            curriculum_versions=versions[program.id],
        )
        for program in programs
    ]


# The curriculum of a program in one version, or a 404.
def get_curriculum(db: Session, program_id: int, version: str) -> models.Curriculum:
    curriculum = db.scalar(
        select(models.Curriculum).where(
            models.Curriculum.program_id == program_id, models.Curriculum.version == version
        )
    )
    if curriculum is None:
        raise NotFoundError("Program or curriculum version not found")
    return curriculum


# The courses of a program's curriculum, with their requirement group and prerequisites.
def list_courses(db: Session, program_id: int, version: str) -> list[Course]:
    curriculum = get_curriculum(db, program_id, version)
    rows = db.execute(
        select(models.Course, models.Requirement.name, models.CurriculumCourse.credits)
        .join(models.CurriculumCourse, models.CurriculumCourse.course_id == models.Course.id)
        .outerjoin(
            models.Requirement, models.Requirement.id == models.CurriculumCourse.requirement_id
        )
        .where(models.CurriculumCourse.curriculum_id == curriculum.id)
        .order_by(models.Requirement.id, models.Course.code)
    ).all()
    prerequisite = models.Course.__table__.alias("prerequisite")
    needs: dict[int, list[str]] = {}
    for course_id, code in db.execute(
        select(models.CoursePrerequisite.course_id, prerequisite.c.code)
        .join(prerequisite, prerequisite.c.id == models.CoursePrerequisite.prerequisite_id)
        .where(
            models.CoursePrerequisite.course_id.in_([course.id for course, _, _ in rows]),
            models.CoursePrerequisite.curriculum_id == curriculum.id,
        )
        .order_by(prerequisite.c.code)
    ):
        needs.setdefault(course_id, []).append(code)
    return [
        Course(
            code=course.code,
            title=course.title,
            credits=credits,
            requirement=requirement,
            prerequisites=needs.get(course.id, []),
        )
        for course, requirement, credits in rows
    ]
