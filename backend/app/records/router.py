"""HTTP endpoints for the student record. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_student_id
from app.core.errors import ErrorResponse
from app.records import service
from app.records.schemas import StudentRecord, StudentRecordIn

router = APIRouter(prefix="/me", tags=["records"])


@router.put(
    "/record",
    response_model=StudentRecord,
    responses={
        401: {"model": ErrorResponse, "description": "Missing or invalid token"},
        422: {"model": ErrorResponse, "description": "Invalid request body"},
    },
)
# PUT /me/record: save the signed-in student's record from onboarding.
def save_record(
    body: StudentRecordIn, student_id: Annotated[str, Depends(get_current_student_id)]
) -> StudentRecord:
    return service.save_record(student_id, body)
