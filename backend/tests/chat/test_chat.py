import pytest

AUTH = {"Authorization": "Bearer mock-STU-001"}


# Both modes return an answer with title, page and version sources.
@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_chat_returns_mock_answer_with_sources(client, mode):
    response = client.post("/chat", json={"mode": mode, "question": "Hi"}, headers=AUTH)

    assert response.status_code == 200
    assert response.json()["answer"]
    assert {"title", "page", "version"} <= set(response.json()["sources"][0])


# No token or a non-mock token returns 401.
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer not-a-mock"}])
def test_chat_requires_valid_token(client, headers):
    response = client.post("/chat", json={"mode": "docs", "question": "Hi"}, headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# A mode other than academic or docs returns 422.
def test_chat_rejects_unknown_mode(client):
    response = client.post("/chat", json={"mode": "other", "question": "Hi"}, headers=AUTH)

    assert response.status_code == 422
