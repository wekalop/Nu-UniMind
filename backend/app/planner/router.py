"""HTTP endpoints for the study plan and the what-if planner. Keep logic in `service.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_student_id
from app.core.errors import ErrorResponse
from app.db.session import get_db
from app.planner import service
from app.planner.schemas import StudyPlan, WhatIfRequest, WhatIfResult

router = APIRouter(prefix="/me/plan", tags=["planner"])

_errors = {
    401: {"model": ErrorResponse, "description": "Missing or invalid token"},
    404: {"model": ErrorResponse, "description": "Student record is not set up"},
}


# GET /me/plan: the signed-in student's remaining courses laid out term by term.
@router.get("", response_model=StudyPlan, responses=_errors)
def get_plan(
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> StudyPlan:
    return service.get_plan(db, student_id)


# POST /me/plan/what-if: try changes on a copy of the plan and compare graduation terms.
@router.post(
    "/what-if",
    response_model=WhatIfResult,
    responses={
        **_errors,
        422: {"model": ErrorResponse, "description": "Invalid change or a course not in the plan"},
    },
)
def what_if(
    body: WhatIfRequest,
    student_id: Annotated[str, Depends(get_current_student_id)],
    db: Annotated[Session, Depends(get_db)],
) -> WhatIfResult:
    return service.get_what_if(db, student_id, body.changes)
