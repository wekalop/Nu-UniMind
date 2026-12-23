import pytest
from fastapi.testclient import TestClient

from app.auth.service import create_access_token
from app.db.models import Student, StudentCredential
from app.db.session import get_db
from app.main import create_app

PROFILE = {"name": "  Hassan Medhat ", "student_no": "221002446"}


# A registered student with an empty profile.
def make_student(db, email):
    student = Student()
    student.credentials = StudentCredential(email=email, password_hash="x")
    db.add(student)
    db.commit()
    return student


# A client on the test database and auth headers for one new student.
@pytest.fixture
def account(db):
    student = make_student(db, "h.medhat2446@nu.edu.eg")
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    headers = {"Authorization": f"Bearer {create_access_token(student.id)}"}
    return TestClient(app), headers


def test_new_profile_has_only_the_email(account):
    client, headers = account

    response = client.get("/me", headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "email": "h.medhat2446@nu.edu.eg",
        "name": None,
        "student_no": None,
        "program": None,
        "curriculum_version": None,
        "record_source": None,
        "transcript_reminder_term": None,
    }


def test_save_profile_trims_and_stores_it(account):
    client, headers = account

    saved = client.put("/me/profile", json=PROFILE, headers=headers)

    assert saved.status_code == 200
    assert client.get("/me", headers=headers).json()["name"] == "Hassan Medhat"
    assert saved.json()["student_no"] == "221002446"


def test_student_no_belongs_to_one_account(account, db):
    client, headers = account
    other = make_student(db, "someone2001@nu.edu.eg")
    other.student_no = "221002446"
    db.commit()

    response = client.put("/me/profile", json=PROFILE, headers=headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "student_no_taken"


def test_saving_the_same_profile_twice_is_fine(account):
    client, headers = account

    client.put("/me/profile", json=PROFILE, headers=headers)

    assert client.put("/me/profile", json=PROFILE, headers=headers).status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"name": "H", "student_no": "221002446"},
        {"name": "Hassan Medhat", "student_no": "22A1"},
        {"name": "Hassan Medhat", "student_no": "123"},
        {"name": "Hassan Medhat"},
    ],
)
def test_invalid_profile_is_rejected(account, body):
    client, headers = account

    assert client.put("/me/profile", json=body, headers=headers).status_code == 422


def test_profile_requires_a_token(client):
    assert client.get("/me").status_code == 401
    assert client.put("/me/profile", json=PROFILE).status_code == 401
