# Login returns the mock token for STU-001.
def test_login_returns_mock_token(client):
    response = client.post("/auth/login", json={"email": "a@example.com", "password": "x"})

    assert response.status_code == 200
    assert response.json() == {"access_token": "mock-STU-001", "token_type": "bearer"}


# The password `wrong-password` returns 401 invalid_credentials.
def test_login_rejects_wrong_password(client):
    body = {"email": "a@example.com", "password": "wrong-password"}
    response = client.post("/auth/login", json=body)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


# A body without a password returns 422 in the error format.
def test_login_rejects_missing_password(client):
    response = client.post("/auth/login", json={"email": "a@example.com"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
