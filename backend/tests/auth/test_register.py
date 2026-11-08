def test_request_code_uses_the_university_domain(client):
    response = client.post("/auth/register/request-code", json={"username": "h.medhat2446"})

    assert response.status_code == 200
    assert response.json()["email"] == "h.medhat2446@nu.edu.eg"


def test_request_code_rejects_other_characters(client):
    body = {"username": "a@evil.com"}

    assert client.post("/auth/register/request-code", json=body).status_code == 422


def test_verify_then_set_password_signs_in(client):
    body = {"username": "h.medhat2446", "code": "123456"}
    token = client.post("/auth/register/verify", json=body).json()["registration_token"]

    body = {"registration_token": token, "password": "long-enough"}
    response = client.post("/auth/register/password", json=body)

    assert response.status_code == 200
    assert response.json()["access_token"].startswith("mock-")


def test_verify_rejects_wrong_code(client):
    body = {"username": "h.medhat2446", "code": "000000"}
    response = client.post("/auth/register/verify", json=body)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_code"
