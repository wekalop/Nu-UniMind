"""Own-record rule (KAN-17): the student id always comes from the token.

These tests check every route, so a new endpoint is covered as soon as it is added.
"""

import re

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.auth.service import create_access_token

# Routes anyone may call without signing in.
PUBLIC_ROUTES = {
    ("GET", "/health"),
    ("GET", "/health/ready"),
    ("POST", "/auth/login"),
    ("POST", "/auth/register/request-code"),
    ("POST", "/auth/register/verify"),
    ("POST", "/auth/register/password"),
    ("POST", "/auth/password-reset/request-code"),
    ("POST", "/auth/password-reset/verify"),
    ("POST", "/auth/password-reset/password"),
    ("POST", "/admin/login"),
}


# Every (method, path) the app serves, ignoring the built-in docs pages.
def _api_routes(client: TestClient) -> list[tuple[str, str]]:
    return [
        (method, route.path)
        for route in client.app.routes
        if isinstance(route, APIRoute)
        for method in route.methods
    ]


# Fill path parameters like {conversation_id} with a value so the URL can be called.
def _concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", path)


# Every route that is not public refuses a request without a token.
def test_every_private_route_needs_a_token(client: TestClient) -> None:
    for method, path in _api_routes(client):
        if (method, path) in PUBLIC_ROUTES:
            continue
        response = client.request(method, _concrete(path), json={})
        assert response.status_code == 401, f"{method} {path} answered without a token"


# No endpoint lets the caller say which student they are: no path, query or body field
# is called student_id. The id can only come from the token.
def test_no_endpoint_takes_a_student_id_from_the_request(client: TestClient) -> None:
    schema = client.app.openapi()
    components = schema["components"]["schemas"]
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            names = {parameter["name"] for parameter in operation.get("parameters", [])}
            body = operation.get("requestBody", {}).get("content", {}).get("application/json")
            if body:
                ref = body["schema"].get("$ref", "")
                names |= set(components.get(ref.split("/")[-1], {}).get("properties", {}))
            assert "student_id" not in names, f"{method.upper()} {path} takes a student_id"


# Student A's token cannot open student B's conversation; it looks like it does not exist.
def test_a_student_cannot_open_another_students_conversation(client: TestClient) -> None:
    owner = {"Authorization": f"Bearer {create_access_token('STU-002')}"}
    other = {"Authorization": f"Bearer {create_access_token('STU-001')}"}
    conversation_id = client.get("/conversations", headers=owner).json()["conversations"][0]["id"]

    assert client.get(f"/conversations/{conversation_id}", headers=owner).status_code == 200
    assert client.get(f"/conversations/{conversation_id}", headers=other).status_code == 404
