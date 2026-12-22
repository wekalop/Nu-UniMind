import json
from pathlib import Path

CONTRACT = Path(__file__).resolve().parents[3] / "docs" / "openapi.json"

# Routes the Conversation History and API Client story depends on.
STORY_ROUTES = {
    ("post", "/auth/login"),
    ("post", "/chat"),
    ("get", "/conversations"),
    ("get", "/conversations/{conversation_id}"),
    ("patch", "/conversations/{conversation_id}"),
    ("delete", "/conversations/{conversation_id}"),
}


def test_contract_file_matches_the_api(client):
    """If this fails, run `python scripts/export_openapi.py` from backend/ and commit the result."""
    assert json.loads(CONTRACT.read_text(encoding="utf-8")) == client.app.openapi()


def test_contract_covers_login_chat_and_history():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    missing = [
        f"{method.upper()} {path}"
        for method, path in sorted(STORY_ROUTES)
        if method not in contract["paths"].get(path, {})
    ]
    assert missing == []
