import pytest
from fastapi.testclient import TestClient

from app.auth.service import hash_password, read_access_token
from app.db.models import Student, StudentCredential
from app.db.session import get_db
from app.main import create_app

EMAIL = "h.medhat2446@nu.edu.eg"
PASSWORD = "long-enough"


# A test client on the test database, with one registered student. Returns the
# client and that student's id.
@pytest.fixture
def account(db):
    student = Student()
    student.credentials = StudentCredential(email=EMAIL, password_hash=hash_password(PASSWORD))
    db.add(student)
    db.commit()

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app), student.id


# The right email and password give a token for that student, and the token opens
# a protected route.
def test_login_returns_a_working_token(account):
    client, student_id = account

    response = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 200
    token = response.json()["access_token"]
    assert read_access_token(token) == str(student_id)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/catalog/faculties", headers=headers).status_code == 200


# The email is matched without caring about capitals or spaces.
def test_login_ignores_email_case(account):
    client, _ = account

    body = {"email": "  H.Medhat2446@NU.edu.eg ", "password": PASSWORD}

    assert client.post("/auth/login", json=body).status_code == 200


# A wrong password and an unknown email give the same 401.
@pytest.mark.parametrize(
    "body",
    [
        {"email": EMAIL, "password": "wrong-password"},
        {"email": "nobody@nu.edu.eg", "password": PASSWORD},
    ],
)
def test_login_rejects_wrong_credentials(account, body):
    client, _ = account

    response = client.post("/auth/login", json=body)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


# A body without a password returns 422 in the error format.
def test_login_rejects_missing_password(client):
    response = client.post("/auth/login", json={"email": EMAIL})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
