import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.service import create_access_token
from app.db.models import Enrollment, Student, StudentCredential
from app.db.session import get_db
from app.main import create_app


# A client on the test database, a new student and their auth headers.
@pytest.fixture
def account(db):
    student = Student()
    student.credentials = StudentCredential(email="record.test0001@nu.edu.eg", password_hash="x")
    db.add(student)
    db.commit()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    headers = {"Authorization": f"Bearer {create_access_token(student.id)}"}
    return TestClient(app), headers, student


# A valid record for the test catalog, with optional changes.
def record(catalog, **changes):
    body = {
        "faculty_id": catalog["faculty"].id,
        "program_id": catalog["program"].id,
        "curriculum_version": "2024",
        "courses": [
            {"code": "TST 101", "term": "Fall 2024", "status": "completed", "grade": "B+"},
            {"code": "TST 102", "term": "Spring 2025", "status": "in_progress"},
        ],
    }
    return body | changes


# The courses saved for a student, as (code, term, status, grade).
def saved_courses(db, student):
    rows = db.scalars(select(Enrollment).where(Enrollment.student_id == student.id))
    return sorted((row.course.code, row.term, row.status, row.grade) for row in rows)


# Saving stores the curriculum, the source and every course.
def test_save_record_stores_curriculum_and_courses(account, catalog, db):
    client, headers, student = account

    response = client.put("/me/record", json=record(catalog), headers=headers)

    assert response.status_code == 200
    assert response.json()["source"] == "self"
    db.refresh(student)
    assert student.curriculum_id == catalog["curriculum"].id
    assert student.record_source == "self"
    assert saved_courses(db, student) == [
        ("TST 101", "Fall 2024", "completed", "B+"),
        ("TST 102", "Spring 2025", "in_progress", None),
    ]


# A second save replaces the first one instead of adding to it.
def test_saving_again_replaces_the_record(account, catalog, db):
    client, headers, student = account
    client.put("/me/record", json=record(catalog), headers=headers)

    sample = record(catalog, source="sample", courses=[])
    response = client.put("/me/record", json=sample, headers=headers)

    assert response.status_code == 200
    db.refresh(student)
    assert student.record_source == "sample"
    assert saved_courses(db, student) == []


# A course code that is not in the chosen curriculum is refused.
def test_course_outside_the_curriculum_is_refused(account, catalog):
    client, headers, _ = account
    unknown = {"code": "XYZ 999", "term": "Fall 2024", "status": "withdrawn"}
    body = record(catalog, courses=[unknown])

    response = client.put("/me/record", json=body, headers=headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unknown_course"


# The same course twice in one term is refused before it reaches the database.
def test_same_course_twice_in_a_term_is_refused(account, catalog):
    client, headers, _ = account
    twice = {"code": "TST 101", "term": "Fall 2024", "status": "withdrawn"}
    body = record(catalog, courses=[twice, twice])

    response = client.put("/me/record", json=body, headers=headers)

    assert response.json()["error"]["code"] == "duplicate_course"


# A program must belong to the faculty sent with it.
def test_program_of_another_faculty_is_not_found(account, catalog):
    client, headers, _ = account

    response = client.put("/me/record", json=record(catalog, faculty_id=999999), headers=headers)

    assert response.status_code == 404


# A completed course needs a grade, other courses take none, and terms look like Fall 2024.
@pytest.mark.parametrize(
    "course",
    [
        {"code": "TST 101", "term": "Fall 2024", "status": "completed"},
        {"code": "TST 101", "term": "Fall 2024", "status": "in_progress", "grade": "A"},
        {"code": "TST 101", "term": "Autumn 2024", "status": "withdrawn"},
    ],
)
def test_grade_and_term_are_checked(account, catalog, course):
    client, headers, _ = account

    response = client.put("/me/record", json=record(catalog, courses=[course]), headers=headers)

    assert response.status_code == 422


# Saving a record needs a signed-in student.
def test_save_record_requires_token(client):
    assert client.put("/me/record", json={}).status_code == 401


# After onboarding, GET /me says which program, version and kind of record the student uses.
def test_profile_shows_the_saved_record(account, catalog):
    client, headers, _ = account
    client.put("/me/record", json=record(catalog, source="sample"), headers=headers)

    profile = client.get("/me", headers=headers).json()

    assert (profile["program"], profile["curriculum_version"], profile["record_source"]) == (
        "BSc Testing",
        "2024",
        "sample",
    )
