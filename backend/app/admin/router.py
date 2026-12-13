"""HTTP endpoints for the admin pages. Keep logic in `service.py`.

The admin signs in at `POST /admin/login` with the username and password from the settings;
every other route needs that admin token. New admin areas (catalog, records, settings) get their
own router file in this folder.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.admin import service
from app.admin.schemas import AdminLoginRequest, AdminStudent, NewStudent
from app.auth.dependencies import require_admin
from app.auth.schemas import LoginResponse
from app.auth.service import admin_login
from app.core.errors import ErrorResponse
from app.db.session import get_db

router = APIRouter(prefix="/admin", tags=["admin"])

_admin_only = {
    "dependencies": [Depends(require_admin)],
    "responses": {
        401: {"model": ErrorResponse, "description": "Missing or invalid token"},
        403: {"model": ErrorResponse, "description": "Not the admin"},
    },
}


# POST /admin/login: sign the admin in and return an admin token.
@router.post(
    "/login",
    response_model=LoginResponse,
    responses={401: {"model": ErrorResponse, "description": "Wrong username or password"}},
)
def login(body: AdminLoginRequest) -> LoginResponse:
    return admin_login(body.username, body.password)


# GET /admin/students: every student account.
@router.get("/students", response_model=list[AdminStudent], **_admin_only)
def list_students(db: Annotated[Session, Depends(get_db)]) -> list[AdminStudent]:
    return service.list_students(db)


# POST /admin/students: add a student account.
@router.post(
    "/students",
    response_model=AdminStudent,
    status_code=status.HTTP_201_CREATED,
    dependencies=_admin_only["dependencies"],
    responses={
        **_admin_only["responses"],
        400: {"model": ErrorResponse, "description": "Weak password"},
        409: {"model": ErrorResponse, "description": "Email or student ID already used"},
        422: {"model": ErrorResponse, "description": "Invalid request body"},
    },
)
def create_student(body: NewStudent, db: Annotated[Session, Depends(get_db)]) -> AdminStudent:
    return service.create_student(db, body)


# DELETE /admin/students/{account_id}: delete a student account and everything it owns.
@router.delete(
    "/students/{account_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=_admin_only["dependencies"],
    responses={
        **_admin_only["responses"],
        404: {"model": ErrorResponse, "description": "Student not found"},
    },
)
def delete_student(account_id: int, db: Annotated[Session, Depends(get_db)]) -> None:
    service.delete_student(db, account_id)
