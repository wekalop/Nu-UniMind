"""HTTP endpoints for the catalog. Keep logic in `service.py`."""

from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_student_id
from app.catalog import service
from app.catalog.schemas import Course, Faculty, Program
from app.core.errors import ErrorResponse

router = APIRouter(
    prefix="/catalog",
    tags=["catalog"],
    dependencies=[Depends(get_current_student_id)],
    responses={401: {"model": ErrorResponse, "description": "Missing or invalid token"}},
)

_not_found = {404: {"model": ErrorResponse, "description": "Not found"}}


# GET /catalog/faculties: every faculty, for the first onboarding step.
@router.get("/faculties", response_model=list[Faculty])
def list_faculties() -> list[Faculty]:
    return service.list_faculties()


# GET /catalog/faculties/{faculty_id}/programs: the majors of one faculty.
@router.get("/faculties/{faculty_id}/programs", response_model=list[Program], responses=_not_found)
def list_programs(faculty_id: str) -> list[Program]:
    return service.list_programs(faculty_id)


# GET /catalog/programs/{program_id}/courses: the courses of a major and version.
@router.get("/programs/{program_id}/courses", response_model=list[Course], responses=_not_found)
def list_courses(program_id: str, version: str) -> list[Course]:
    return service.list_courses(program_id, version)
