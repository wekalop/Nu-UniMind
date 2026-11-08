"""Catalog logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
Mock: fixed data until the catalog tables are seeded.
"""

from app.catalog.schemas import Course, Faculty, Program
from app.core.errors import NotFoundError

_FACULTIES = [Faculty(id="itcs", name="Information Technology and Computer Science")]
_PROGRAMS = {
    "itcs": [Program(id="bsc-cs", name="BSc Computer Science", curriculum_versions=["2023"])]
}
_COURSES = {
    ("bsc-cs", "2023"): [
        Course(code="CSCI 211", title="Data Structures", credits=3),
        Course(code="CSCI 305", title="Algorithms", credits=3),
        Course(code="MATH 251", title="Probability and Statistics", credits=3),
    ]
}


# Return every faculty (mock data for now).
def list_faculties() -> list[Faculty]:
    return _FACULTIES


# Return the majors of a faculty, or 404 if the faculty is unknown.
def list_programs(faculty_id: str) -> list[Program]:
    if faculty_id not in _PROGRAMS:
        raise NotFoundError("Faculty not found")
    return _PROGRAMS[faculty_id]


# Return the courses of a major and curriculum version, or 404 if unknown.
def list_courses(program_id: str, version: str) -> list[Course]:
    if (program_id, version) not in _COURSES:
        raise NotFoundError("Program or curriculum version not found")
    return _COURSES[(program_id, version)]
