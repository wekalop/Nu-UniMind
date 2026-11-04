import pytest

AUTH = {"Authorization": "Bearer mock-token"}


@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_chat_returns_mock_answer_with_sources(client, mode):
    response = client.post("/chat", json={"mode": mode, "question": "Hi"}, headers=AUTH)

    assert response.status_code == 200
    assert response.json()["answer"]
    assert set(response.json()["sources"][0]) == {"title", "page", "version"}


def test_chat_requires_token(client):
    response = client.post("/chat", json={"mode": "docs", "question": "Hi"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_chat_rejects_unknown_mode(client):
    response = client.post("/chat", json={"mode": "other", "question": "Hi"}, headers=AUTH)

    assert response.status_code == 422
