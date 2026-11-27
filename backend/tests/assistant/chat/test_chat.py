import pytest

from app.auth.service import create_access_token

AUTH = {"Authorization": f"Bearer {create_access_token(1)}"}


@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_chat_returns_mock_answer_with_sources(client, mode):
    response = client.post("/chat", json={"mode": mode, "question": "Hi"}, headers=AUTH)

    assert response.status_code == 200
    assert response.json()["answer"]
    assert {"title", "page", "version"} <= set(response.json()["sources"][0])


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer not-a-token"}])
def test_chat_requires_valid_token(client, headers):
    response = client.post("/chat", json={"mode": "docs", "question": "Hi"}, headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_chat_rejects_unknown_mode(client):
    response = client.post("/chat", json={"mode": "other", "question": "Hi"}, headers=AUTH)

    assert response.status_code == 422
