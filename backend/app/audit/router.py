"""HTTP endpoint for the graduation audit. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.audit import service
from app.audit.schemas import GraduationAudit
from app.auth.dependencies import get_current_student_id
from app.core.errors import ErrorResponse
from app.db.session import get_db

router = APIRouter(prefix="/me", tags=["audit"])


# GET /me/audit: the signed-in student's requirement groups, credits and GPA.
@router.get(
    "/audit",
    response_model=GraduationAudit,
    responses={
        401: {"model": ErrorResponse, "description": "Missing or invalid token"},
        404: {"model": ErrorResponse, "description": "Student record is not set up"},
    },
)
def get_audit(
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> GraduationAudit:
    return service.get_audit(db, student_id)
