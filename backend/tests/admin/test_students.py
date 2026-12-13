"""Admin pages: the admin signs in from the settings, and only the admin token manages students."""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select

from app.auth.service import create_access_token
from app.core.config import get_settings
from app.db import models
from app.db.session import get_db
from app.main import create_app

NEW_STUDENT = {
    "email": "  New.Student2001@nu.edu.eg ",
    "name": "New Student",
    "student_no": "221002001",
    "password": "Strong#Pass1",
}


ADMIN_PASSWORD = "Test#Admin1"


# A registered student account.
def make_account(db, email):
    student = models.Student(name="Test Person")
    student.credentials = models.StudentCredential(email=email, password_hash="x")
    db.add(student)
    db.commit()
    return student


# Auth headers for an account.
def headers_for(student):
    return {"Authorization": f"Bearer {create_access_token(student.id)}"}


# A client on the test database, with the admin password set for the test.
@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_password", SecretStr(ADMIN_PASSWORD))
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


# Headers for the signed-in admin, from the real login route.
@pytest.fixture
def admin(client):
    response = client.post("/admin/login", json={"username": "admin", "password": ADMIN_PASSWORD})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


# The right username and password give a token; a wrong one gives the student login error.
@pytest.mark.parametrize(
    ("username", "password", "status"),
    [("admin", ADMIN_PASSWORD, 200), ("admin", "wrong", 401), ("root", ADMIN_PASSWORD, 401)],
)
def test_admin_login(client, username, password, status):
    response = client.post("/admin/login", json={"username": username, "password": password})

    assert response.status_code == status


# With no admin password in the settings, nobody can sign in as admin.
def test_admin_login_is_off_without_a_password(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_password", SecretStr(""))

    response = client.post("/admin/login", json={"username": "admin", "password": "x"})

    assert response.status_code == 401


# The admin token is not a student token, so student routes refuse it.
def test_the_admin_token_does_not_open_student_routes(client, admin):
    assert client.get("/me", headers=admin).status_code == 401


# A normal student gets 403 on every admin route.
@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/admin/students"), ("POST", "/admin/students"), ("DELETE", "/admin/students/1")],
)
def test_a_normal_student_is_refused(client, db, method, path):
    student = make_account(db, "normal.student@nu.edu.eg")

    response = client.request(method, path, json=NEW_STUDENT, headers=headers_for(student))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


# A broken token is refused with 401.
def test_a_broken_token_is_refused(client):
    headers = {"Authorization": "Bearer not-a-token"}

    assert client.get("/admin/students", headers=headers).status_code == 401


# The list shows every account that can sign in.
def test_admin_lists_the_students(client, db, admin):
    make_account(db, "listed.student@nu.edu.eg")

    response = client.get("/admin/students", headers=admin)

    assert response.status_code == 200
    emails = {row["email"] for row in response.json()}
    assert "listed.student@nu.edu.eg" in emails


# The new account is stored with a normalised email and can sign in with its password.
def test_admin_adds_a_student_who_can_sign_in(client, admin):
    response = client.post("/admin/students", json=NEW_STUDENT, headers=admin)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new.student2001@nu.edu.eg"
    assert body["name"] == "New Student"
    assert body["student_no"] == "221002001"
    login = client.post(
        "/auth/login",
        json={"email": "new.student2001@nu.edu.eg", "password": NEW_STUDENT["password"]},
    )
    assert login.status_code == 200


# A taken email is refused with the same 409 as registration.
def test_an_email_can_have_one_account(client, db, admin):
    make_account(db, "new.student2001@nu.edu.eg")

    response = client.post("/admin/students", json=NEW_STUDENT, headers=admin)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "already_registered"


# A university ID already linked to another account is refused.
def test_a_student_id_can_have_one_account(client, db, admin):
    other = make_account(db, "other.student@nu.edu.eg")
    other.student_no = NEW_STUDENT["student_no"]
    db.commit()

    response = client.post("/admin/students", json=NEW_STUDENT, headers=admin)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "student_no_taken"


# The registration password rules apply to accounts an admin adds.
def test_a_weak_password_is_refused(client, admin):
    body = {**NEW_STUDENT, "password": "weakpassword"}

    response = client.post("/admin/students", json=body, headers=admin)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "weak_password"


# Only a @nu.edu.eg address with a valid username is accepted.
@pytest.mark.parametrize("email", ["someone@gmail.com", "@nu.edu.eg", "a b@nu.edu.eg"])
def test_only_a_university_email_is_accepted(client, admin, email):
    body = {**NEW_STUDENT, "email": email}

    response = client.post("/admin/students", json=body, headers=admin)

    assert response.status_code == 422


# Deleting a student also deletes their login, enrollments, conversations and messages.
def test_admin_deletes_a_student_and_everything_they_own(client, db, admin):
    student = make_account(db, "leaving.student@nu.edu.eg")
    course = models.Course(code="ADM 101", title="Admin Testing", credits=3)
    db.add(course)
    db.flush()
    db.add(
        models.Enrollment(
            student_id=student.id, course_id=course.id, term="Fall 2025", status="in_progress"
        )
    )
    conversation = models.Conversation(student_id=student.id, mode="docs", title="Hi")
    db.add(conversation)
    db.flush()
    db.add(models.Message(conversation_id=conversation.id, role="user", content="Hello"))
    db.commit()
    student_id, conversation_id = student.id, conversation.id

    response = client.delete(f"/admin/students/{student_id}", headers=admin)

    assert response.status_code == 204
    for model, column, value in [
        (models.Student, models.Student.id, student_id),
        (models.StudentCredential, models.StudentCredential.student_id, student_id),
        (models.Enrollment, models.Enrollment.student_id, student_id),
        (models.Conversation, models.Conversation.student_id, student_id),
        (models.Message, models.Message.conversation_id, conversation_id),
    ]:
        left = db.scalar(select(func.count()).select_from(model).where(column == value))
        assert left == 0, f"{model.__tablename__} still has rows"


# Deleting an account that does not exist is 404.
def test_deleting_a_missing_student_is_404(client, admin):
    response = client.delete("/admin/students/999999999", headers=admin)

    assert response.status_code == 404
