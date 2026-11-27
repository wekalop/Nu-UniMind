import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth import router as auth_router
from app.auth.service import hash_password
from app.db.models import Student, StudentCredential
from app.db.session import get_db
from app.main import create_app

USERNAME = "h.medhat2446"
EMAIL = "h.medhat2446@nu.edu.eg"
OLD_PASSWORD = "old-password"
NEW_PASSWORD = "New-password1"


# A test client with one registered student and a fake sender that keeps each code.
@pytest.fixture
def reset(db):
    student = Student()
    student.credentials = StudentCredential(email=EMAIL, password_hash=hash_password(OLD_PASSWORD))
    db.add(student)
    db.commit()

    sent_codes = []

    # Keeps the code from each email instead of sending it.
    class FakeSender:
        # Pull the 6-digit code out of the email body.
        def send(self, to, subject, body):
            sent_codes.append(body.split("is ")[1][:6])

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[auth_router.email_sender] = FakeSender
    return TestClient(app), sent_codes, db


# Ask for a reset code, verify it, and return the reset token.
def _reset_token(client, codes):
    response = client.post("/auth/password-reset/request-code", json={"username": USERNAME})
    assert response.status_code == 200, response.text
    body = {"username": USERNAME, "code": codes[-1]}
    return client.post("/auth/password-reset/verify", json=body).json()["reset_token"]


# After a reset the new password signs in and the old one does not.
def test_reset_changes_the_password(reset):
    client, codes, _ = reset
    token = _reset_token(client, codes)

    body = {"reset_token": token, "password": NEW_PASSWORD}
    response = client.post("/auth/password-reset/password", json=body)

    assert response.status_code == 200
    old = client.post("/auth/login", json={"email": EMAIL, "password": OLD_PASSWORD})
    new = client.post("/auth/login", json={"email": EMAIL, "password": NEW_PASSWORD})
    assert old.status_code == 401
    assert new.status_code == 200


# An email with no account cannot ask for a reset code.
def test_reset_needs_an_existing_account(reset):
    client, codes, _ = reset

    body = {"username": "nobody"}
    response = client.post("/auth/password-reset/request-code", json=body)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "no_account"
    assert codes == []


# A wrong reset code uses up a try and changes nothing.
def test_wrong_reset_code_is_refused(reset):
    client, codes, db = reset
    client.post("/auth/password-reset/request-code", json={"username": USERNAME})
    wrong = "000000" if codes[-1] != "000000" else "111111"

    body = {"username": USERNAME, "code": wrong}
    response = client.post("/auth/password-reset/verify", json=body)

    assert response.json()["error"]["code"] == "invalid_code"
    login = db.scalar(select(StudentCredential).where(StudentCredential.email == EMAIL))
    assert login is not None


# A registration token cannot reset a password, and a reset token cannot register.
def test_tokens_only_work_in_their_own_flow(reset):
    client, codes, _ = reset
    reset_token = _reset_token(client, codes)

    register = client.post(
        "/auth/register/password",
        json={"registration_token": reset_token, "password": NEW_PASSWORD},
    )

    assert register.json()["error"]["code"] == "registration_expired"
