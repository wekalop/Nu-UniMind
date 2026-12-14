"""DB-backed fixture for chat persistence tests."""

import pytest
from fastapi.testclient import TestClient

from app.auth.service import create_access_token
from app.db.models import Student
from app.db.session import get_db
from app.main import create_app


@pytest.fixture
def chat(db):
    owner = Student(name="Chat Owner")
    other = Student(name="Chat Other")
    db.add_all([owner, other])
    db.commit()

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db

    return {
        "client": TestClient(app),
        "db": db,
        "owner": owner,
        "other": other,
        "headers": {"Authorization": f"Bearer {create_access_token(owner.id)}"},
        "other_headers": {"Authorization": f"Bearer {create_access_token(other.id)}"},
    }
