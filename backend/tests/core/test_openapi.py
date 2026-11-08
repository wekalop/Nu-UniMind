import json
from pathlib import Path

CONTRACT = Path(__file__).resolve().parents[3] / "docs" / "openapi.json"


# docs/openapi.json must match what the app serves.
def test_contract_file_matches_the_api(client):
    """If this fails, run `python scripts/export_openapi.py` from backend/ and commit the result."""
    assert json.loads(CONTRACT.read_text(encoding="utf-8")) == client.app.openapi()
