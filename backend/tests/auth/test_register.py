# The code goes to <username>@nu.edu.eg.
def test_request_code_uses_the_university_domain(client):
    response = client.post("/auth/register/request-code", json={"username": "h.medhat2446"})

    assert response.status_code == 200
    assert response.json()["email"] == "h.medhat2446@nu.edu.eg"


# A username with characters like @ is rejected.
def test_request_code_rejects_other_characters(client):
    body = {"username": "a@evil.com"}

    assert client.post("/auth/register/request-code", json=body).status_code == 422


# Verify, then set a password, and get a login token.
def test_verify_then_set_password_signs_in(client):
    body = {"username": "h.medhat2446", "code": "123456"}
    token = client.post("/auth/register/verify", json=body).json()["registration_token"]

    body = {"registration_token": token, "password": "long-enough"}
    response = client.post("/auth/register/password", json=body)

    assert response.status_code == 200
    assert response.json()["access_token"].startswith("mock-")


# The code 000000 is rejected with invalid_code.
def test_verify_rejects_wrong_code(client):
    body = {"username": "h.medhat2446", "code": "000000"}
    response = client.post("/auth/register/verify", json=body)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_code"


# The verification email goes to the student and contains the code.
def test_verification_email_contains_the_code():
    from app.auth.service import send_verification_code

    sent = []

    # Records sent emails instead of sending them.
    class FakeSender:
        # Keep the email in the list.
        def send(self, to, subject, body):
            sent.append((to, subject, body))

    send_verification_code(FakeSender(), "h.medhat2446@nu.edu.eg", "482913")

    assert sent[0][0] == "h.medhat2446@nu.edu.eg"
    assert "482913" in sent[0][2]
