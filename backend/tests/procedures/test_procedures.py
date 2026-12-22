"""University procedures: the catalog and the guides, read from the real guide files."""

import pytest

from app.auth.service import create_access_token
from app.procedures import service

AUTH = {"Authorization": f"Bearer {create_access_token(1)}"}


# Docker only mounts the guides when the stack runs with Compose.
pytestmark = pytest.mark.skipif(not service.GUIDES.is_dir(), reason="Guides are not mounted")


# Every guide file must be readable, so a badly formatted new guide fails here.
def test_catalog_lists_every_guide(client):
    response = client.get("/procedures", headers=AUTH)

    assert response.status_code == 200
    services = response.json()
    assert {item["slug"] for item in services} == {p.stem for p in service.GUIDES.glob("*.md")}
    assert [item["title"] for item in services] == sorted(item["title"] for item in services)
    transcript = next(item for item in services if item["slug"] == "transcript-request")
    assert transcript == {
        "slug": "transcript-request",
        "title": "Transcript Request",
        "category": "University Documents",
        "aliases": ["Official transcript", "academic transcript"],
    }


# The guide comes without the lines already returned as fields.
def test_detail_returns_the_guide(client):
    guide = client.get("/procedures/transcript-request", headers=AUTH).json()

    assert "## How to request a transcript" in guide["content"]
    assert "EGP 100" in guide["content"]
    assert "**Category**" not in guide["content"]


@pytest.mark.parametrize("slug", ["no-such-service", "..%2F..%2Fsources%2Fprocedures", ".gitkeep"])
def test_unknown_service_is_404(client, slug):
    assert client.get(f"/procedures/{slug}", headers=AUTH).status_code == 404


@pytest.mark.parametrize("path", ["/procedures", "/procedures/transcript-request"])
def test_procedures_need_sign_in(client, path):
    assert client.get(path).status_code == 401
