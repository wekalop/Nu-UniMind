"""HTTP endpoints for the knowledge service. Keep logic in `service.py`."""

from fastapi import APIRouter

router = APIRouter(prefix="/procedures", tags=["procedures"])
