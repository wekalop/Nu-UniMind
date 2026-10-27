"""HTTP endpoints for the auth. Keep logic in `service.py`."""

from fastapi import APIRouter

router = APIRouter(prefix="/auth", tags=["auth"])
