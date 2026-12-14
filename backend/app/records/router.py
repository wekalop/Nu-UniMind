"""HTTP endpoints for the student's profile and record. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_student_id
from app.core.errors import ErrorResponse
from app.db.session import get_db
from app.records import service
from app.records.schemas import Profile, ProfileIn, StudentRecord, StudentRecordIn

router = APIRouter(prefix="/me", tags=["records"])

_unauthorized = {401: {"model": ErrorResponse, "description": "Missing or invalid token"}}
_invalid_body = {422: {"model": ErrorResponse, "description": "Invalid request body"}}


# GET /me: the signed-in student's profile (email, name, student ID).
@router.get("", response_model=Profile, responses=_unauthorized)
def get_profile(
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> Profile:
    return service.get_profile(db, student_id)


# PUT /me/profile: save the name and university ID asked for after registration.
@router.put(
    "/profile",
    response_model=Profile,
    responses={
        **_unauthorized,
        409: {"model": ErrorResponse, "description": "Student ID linked to another account"},
        **_invalid_body,
    },
)
def save_profile(
    body: ProfileIn,
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> Profile:
    return service.save_profile(db, student_id, body)


# PUT /me/record: save the record from onboarding, replacing any earlier one.
@router.put(
    "/record",
    response_model=StudentRecord,
    responses={
        **_unauthorized,
        404: {"model": ErrorResponse, "description": "Program or curriculum version not found"},
        422: {
            "model": ErrorResponse,
            "description": "Invalid body, a course outside the curriculum or listed twice",
        },
    },
)
def save_record(
    body: StudentRecordIn,
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> StudentRecord:
    return service.save_record(db, student_id, body)
