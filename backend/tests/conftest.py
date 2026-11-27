"""Shared pytest fixtures."""

import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LOG_LEVEL", "WARNING")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


# A database session for one test. Everything it writes is rolled back afterwards.
# Skips the test when PostgreSQL is not running or has no tables yet.
@pytest.fixture
def db():
    from sqlalchemy import inspect
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session

    from app.db.session import get_engine

    try:
        connection = get_engine().connect()
    except OperationalError:
        pytest.skip("PostgreSQL is not running")
    has_tables = inspect(connection).has_table("verification_codes")
    connection.rollback()
    if not has_tables:
        connection.close()
        pytest.skip("Run `alembic upgrade head` first")

    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    transaction.rollback()
    connection.close()
