"""HTTP endpoints for the assistant core. Keep logic in `service.py`."""

from fastapi import APIRouter

router = APIRouter(prefix="/chat", tags=["chat"])
