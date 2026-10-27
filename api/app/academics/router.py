"""HTTP endpoints for the academic engine. Keep logic in `service.py`."""

from fastapi import APIRouter

router = APIRouter(prefix="/academics", tags=["academics"])
