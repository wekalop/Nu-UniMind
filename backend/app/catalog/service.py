"""Catalog logic: faculties, their majors and the courses of each curriculum, read from PostgreSQL.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog.schemas import Course, Faculty, Program
from app.core.errors import AppError, NotFoundError, UnauthorizedError
from app.db import models

OLDER_CURRICULA = {
    "BSc Artificial Intelligence": "2019",
    "BSc Biomedical Informatics": "2018",
    "BSc Computer Science": "2017",
}


def cohort_curriculum(program_name: str, student_no: str | None) -> str | None:
    prefix = (student_no or "")[:2]
    if program_name not in OLDER_CURRICULA or len(prefix) != 2 or not prefix.isdecimal():
        return None
    return OLDER_CURRICULA[program_name] if int(prefix) <= 24 else "22-23"


def onboarding_curriculum(db: Session, student_id: int, program_id: int) -> models.Curriculum:
    student = db.get(models.Student, student_id)
    if student is None or student.credentials is None:
        raise UnauthorizedError("Missing or invalid token")
    program = db.get(models.Program, program_id)
    if program is None:
        raise NotFoundError("Program not found")
    version = cohort_curriculum(program.name, student.student_no)
    if version is None:
        raise AppError(
            "A supported major and a NU student ID are required to determine your curriculum.",
            status_code=422,
        )
    return get_curriculum(db, program.id, version)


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
