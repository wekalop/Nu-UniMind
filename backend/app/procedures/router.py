"""HTTP endpoints for the university procedures. Keep logic in `service.py`."""

from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_student_id
from app.core.errors import ErrorResponse
from app.procedures import service
from app.procedures.schemas import Procedure, ProcedureDetail

router = APIRouter(
    prefix="/procedures",
    tags=["procedures"],
    dependencies=[Depends(get_current_student_id)],
    responses={401: {"model": ErrorResponse, "description": "Missing or invalid token"}},
)


# GET /procedures: the services catalog.
@router.get("", response_model=list[Procedure])
def list_procedures() -> list[Procedure]:
    return service.list_procedures()


# GET /procedures/{slug}: one service with its guide.
@router.get(
    "/{slug}",
    response_model=ProcedureDetail,
    responses={404: {"model": ErrorResponse, "description": "Procedure not found"}},
)
def get_procedure(slug: str) -> ProcedureDetail:
    return service.get_procedure(slug)
