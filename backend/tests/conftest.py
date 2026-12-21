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


# A tiny made-up catalog inside the test transaction: one faculty, one major with a 2024
# curriculum, two requirement groups and three courses (TST 102 needs TST 101).
@pytest.fixture
def catalog(db):
    from datetime import date

    from app.db import models

    faculty = models.Faculty(name="Test Faculty of Testing")
    db.add(faculty)
    db.flush()
    program = models.Program(faculty_id=faculty.id, name="BSc Testing", total_credits=9)
    db.add(program)
    db.flush()
    curriculum = models.Curriculum(
        program_id=program.id, version="2024", effective_from=date(2024, 9, 1)
    )
    db.add(curriculum)
    db.flush()
    core = models.Requirement(curriculum_id=curriculum.id, name="Core", min_credits=6)
    extra = models.Requirement(curriculum_id=curriculum.id, name="Extra", min_credits=0)
    courses = [
        models.Course(code="TST 101", title="Testing I"),
        models.Course(code="TST 102", title="Testing II"),
        models.Course(code="TST 001", title="Testing Lab"),
    ]
    db.add_all([core, extra, *courses])
    db.flush()
    for course, group, credits in zip(courses, [core, core, extra], [3, 3, 0], strict=True):
        db.add(
            models.CurriculumCourse(
                curriculum_id=curriculum.id,
                course_id=course.id,
                requirement_id=group.id,
                credits=credits,
            )
        )
    db.flush()
    db.add(
        models.CoursePrerequisite(
            curriculum_id=curriculum.id,
            course_id=courses[1].id,
            prerequisite_id=courses[0].id,
        )
    )
    db.commit()
    return {"faculty": faculty, "program": program, "curriculum": curriculum}
