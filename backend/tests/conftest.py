"""Shared pytest fixtures."""

import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LOG_LEVEL", "WARNING")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


# A test client for a fresh app, used by most tests.
@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())
