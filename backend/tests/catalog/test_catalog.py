import pytest
from fastapi.testclient import TestClient

from app.auth.service import create_access_token
from app.db.session import get_db
from app.main import create_app

AUTH = {"Authorization": f"Bearer {create_access_token(1)}"}


# A client that reads the test database.
@pytest.fixture
def api(db):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


# Onboarding walks faculty → major → courses, and every step comes from the database.
def test_faculty_then_programs_then_courses(api, catalog):
    faculties = api.get("/catalog/faculties", headers=AUTH).json()
    faculty = next(item for item in faculties if item["name"] == "Test Faculty of Testing")

    programs = api.get(f"/catalog/faculties/{faculty['id']}/programs", headers=AUTH).json()
    assert programs == [
        {
            "id": catalog["program"].id,
            "name": "BSc Testing",
            "total_credits": 9,
            "curriculum_versions": ["2024"],
        }
    ]

    url = f"/catalog/programs/{programs[0]['id']}/courses"
    courses = api.get(url, params={"version": "2024"}, headers=AUTH).json()
    assert [course["code"] for course in courses] == ["TST 101", "TST 102", "TST 001"]
    assert courses[1] == {
        "code": "TST 102",
        "title": "Testing II",
        "credits": 3,
        "requirement": "Core",
        "prerequisites": ["TST 101"],
    }
    assert courses[2]["credits"] == 0


# A faculty id that does not exist is a 404.
def test_unknown_faculty_is_not_found(api, db):
    assert api.get("/catalog/faculties/999999/programs", headers=AUTH).status_code == 404


# A curriculum version the program does not have is a 404.
def test_unknown_curriculum_version_is_not_found(api, catalog):
    url = f"/catalog/programs/{catalog['program'].id}/courses"

    assert api.get(url, params={"version": "1999"}, headers=AUTH).status_code == 404


# The catalog is for signed-in students only.
def test_catalog_requires_token(client):
    assert client.get("/catalog/faculties").status_code == 401
