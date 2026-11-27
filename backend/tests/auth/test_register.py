import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth import router as auth_router
from app.auth.service import read_access_token, send_verification_code
from app.db.models import StudentCredential, VerificationCode
from app.db.session import get_db
from app.main import create_app

USERNAME = "h.medhat2446"
EMAIL = "h.medhat2446@nu.edu.eg"


# A test client wired to the test database and a fake sender that keeps each code.
@pytest.fixture
def registration(db):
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


# Ask for a code and return it.
def _request_code(client, codes):
    response = client.post("/auth/register/request-code", json={"username": USERNAME})
    assert response.status_code == 200, response.text
    return codes[-1]


# The code goes to <username>@nu.edu.eg, and only its hash is stored.
def test_request_code_emails_the_university_address(registration):
    client, codes, db = registration

    code = _request_code(client, codes)

    row = db.scalar(select(VerificationCode).where(VerificationCode.email == EMAIL))
    assert row is not None
    assert code not in row.code_hash


# Asking again within a minute is refused.
def test_request_code_has_a_cooldown(registration):
    client, codes, _ = registration
    _request_code(client, codes)

    response = client.post("/auth/register/request-code", json={"username": USERNAME})

    assert response.status_code == 429


# The full flow: request, verify, set password, and the account exists.
def test_full_registration_creates_the_account(registration):
    client, codes, db = registration
    code = _request_code(client, codes)

    body = {"username": USERNAME, "code": code}
    token = client.post("/auth/register/verify", json=body).json()["registration_token"]
    body = {"registration_token": token, "password": "Long-enough1"}
    response = client.post("/auth/register/password", json=body)

    assert response.status_code == 200
    login = db.scalar(select(StudentCredential).where(StudentCredential.email == EMAIL))
    assert login is not None
    assert login.password_hash != "Long-enough1"
    assert read_access_token(response.json()["access_token"]) == str(login.student_id)


# A wrong code uses up a try; after five, even the right code is refused.
def test_wrong_codes_run_out_of_tries(registration):
    client, codes, _ = registration
    code = _request_code(client, codes)
    wrong = "000000" if code != "000000" else "111111"

    for _ in range(5):
        response = client.post("/auth/register/verify", json={"username": USERNAME, "code": wrong})
        assert response.json()["error"]["code"] == "invalid_code"
    response = client.post("/auth/register/verify", json={"username": USERNAME, "code": code})

    assert response.json()["error"]["code"] == "too_many_tries"


# A code cannot be used twice.
def test_code_works_only_once(registration):
    client, codes, _ = registration
    code = _request_code(client, codes)
    client.post("/auth/register/verify", json={"username": USERNAME, "code": code})

    response = client.post("/auth/register/verify", json={"username": USERNAME, "code": code})

    assert response.json()["error"]["code"] == "code_expired"


# A registered email cannot register again.
def test_registered_email_cannot_register_again(registration):
    client, codes, _ = registration
    code = _request_code(client, codes)
    body = {"username": USERNAME, "code": code}
    token = client.post("/auth/register/verify", json=body).json()["registration_token"]
    client.post(
        "/auth/register/password", json={"registration_token": token, "password": "Long-enough1"}
    )

    response = client.post("/auth/register/request-code", json={"username": USERNAME})

    assert response.status_code == 409


# A made-up registration token is refused.
def test_fake_registration_token_is_refused(registration):
    client, _, _ = registration

    body = {"registration_token": "not-a-token", "password": "Long-enough1"}
    response = client.post("/auth/register/password", json=body)

    assert response.json()["error"]["code"] == "registration_expired"


# A username with characters like @ is rejected before anything is sent.
def test_request_code_rejects_other_characters(client):
    body = {"username": "a@evil.com"}

    assert client.post("/auth/register/request-code", json=body).status_code == 422


# The verification email goes to the student and contains the code.
def test_verification_email_contains_the_code():
    sent = []

    # Records sent emails instead of sending them.
    class FakeSender:
        # Keep the email in the list.
        def send(self, to, subject, body):
            sent.append((to, subject, body))

    send_verification_code(FakeSender(), EMAIL, "482913")

    assert sent[0][0] == EMAIL
    assert "482913" in sent[0][2]


# Passwords without an uppercase letter, a number or a special character, or shorter than
# 8 characters, are refused, and no account is created.
@pytest.mark.parametrize("password", ["long-enough1", "Long-enough!", "Longenough1", "Sh0rt!"])
def test_weak_password_is_refused(registration, password):
    client, codes, db = registration
    code = _request_code(client, codes)
    body = {"username": USERNAME, "code": code}
    token = client.post("/auth/register/verify", json=body).json()["registration_token"]

    body = {"registration_token": token, "password": password}
    response = client.post("/auth/register/password", json=body)

    assert response.status_code in (400, 422)
    assert db.scalar(select(StudentCredential).where(StudentCredential.email == EMAIL)) is None
