"""HTTP endpoints for the student's profile and record. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_student_id
from app.catalog.service import get_curriculum
from app.core.errors import AppError, ErrorResponse
from app.db.session import get_db
from app.records import service
from app.records.schemas import (
    Profile,
    ProfileIn,
    StudentRecord,
    StudentRecordIn,
    Transcript,
    TranscriptPreview,
)
from app.records.transcript import MAX_TRANSCRIPT_BYTES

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


# PUT /me/record: replace manual entries and keep confirmed transcripts.
@router.put(
    "/record",
    response_model=StudentRecord,
    responses={
        **_unauthorized,
        404: {"model": ErrorResponse, "description": "Program or curriculum version not found"},
        409: {"model": ErrorResponse, "description": "Conflict with a confirmed transcript"},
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


async def _read_transcript_pdf(request: Request) -> bytes:
    pdf = bytearray()
    async for chunk in request.stream():
        if len(pdf) + len(chunk) > MAX_TRANSCRIPT_BYTES:
            raise AppError("Grades report exceeds 5 MB", status_code=413)
        pdf.extend(chunk)
    return bytes(pdf)


@router.post(
    "/transcripts/preview",
    responses={
        **_unauthorized,
        **_invalid_body,
        413: {"model": ErrorResponse, "description": "Grades report exceeds 5 MB"},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
def preview_transcript(
    student_id: Annotated[str, Depends(get_current_student_id)],
    pdf: Annotated[bytes, Depends(_read_transcript_pdf)],
    db: Annotated[Session, Depends(get_db)],
    curriculum_id: int | None = None,
    program_id: int | None = None,
    version: str | None = None,
) -> TranscriptPreview:
    """Preview a report using the selected program and version or the saved curriculum."""
    if program_id is not None and version is not None:
        curriculum_id = get_curriculum(db, program_id, version).id
    return service.preview_transcript(db, student_id, pdf, curriculum_id)


@router.put("/transcripts", responses={**_unauthorized, **_invalid_body})
def confirm_transcript(
    body: Transcript,
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
    curriculum_id: int | None = None,
) -> Transcript:
    """Save reviewed course results for one term, leaving other attempts intact."""
    return service.confirm_transcript(db, student_id, body, curriculum_id)
