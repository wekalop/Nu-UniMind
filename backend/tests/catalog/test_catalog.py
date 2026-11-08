AUTH = {"Authorization": "Bearer mock-STU-001"}


# Walk faculty -> major -> courses, like onboarding does.
def test_faculty_then_programs_then_courses(client):
    faculty = client.get("/catalog/faculties", headers=AUTH).json()[0]
    program = client.get(f"/catalog/faculties/{faculty['id']}/programs", headers=AUTH).json()[0]
    url = f"/catalog/programs/{program['id']}/courses"
    params = {"version": program["curriculum_versions"][0]}
    courses = client.get(url, params=params, headers=AUTH).json()

    assert courses
    assert all(course["credits"] > 0 for course in courses)


# An unknown faculty returns 404.
def test_unknown_faculty_is_not_found(client):
    response = client.get("/catalog/faculties/nope/programs", headers=AUTH)

    assert response.status_code == 404


# The catalog needs a token.
def test_catalog_requires_token(client):
    assert client.get("/catalog/faculties").status_code == 401
