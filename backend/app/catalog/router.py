"""HTTP endpoints for the catalog. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_student_id
from app.catalog import service
from app.catalog.schemas import Course, Faculty, Program
from app.core.errors import ErrorResponse
from app.db.session import get_db

router = APIRouter(
    prefix="/catalog",
    tags=["catalog"],
    dependencies=[Depends(get_current_student_id)],
    responses={401: {"model": ErrorResponse, "description": "Missing or invalid token"}},
)

_not_found = {404: {"model": ErrorResponse, "description": "Not found"}}


# GET /catalog/faculties: every faculty, for the first onboarding step.
@router.get("/faculties", response_model=list[Faculty])
def list_faculties(db: Annotated[Session, Depends(get_db)]) -> list[Faculty]:
    return service.list_faculties(db)


# GET /catalog/faculties/{id}/programs: the majors of a faculty and their curriculum versions.
@router.get("/faculties/{faculty_id}/programs", response_model=list[Program], responses=_not_found)
def list_programs(faculty_id: int, db: Annotated[Session, Depends(get_db)]) -> list[Program]:
    return service.list_programs(db, faculty_id)


# GET /catalog/programs/{id}/courses?version=: the courses of one curriculum.
@router.get("/programs/{program_id}/courses", response_model=list[Course], responses=_not_found)
def list_courses(
    program_id: int, version: str, db: Annotated[Session, Depends(get_db)]
) -> list[Course]:
    return service.list_courses(db, program_id, version)
