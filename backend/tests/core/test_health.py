from fastapi.testclient import TestClient

from app.main import create_app


# GET /health answers ok with the environment.
def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["env"] == "test"


# The caller's X-Request-ID comes back on the response.
def test_every_response_has_request_id(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "abc123"})

    assert response.headers["X-Request-ID"] == "abc123"


# An unknown route returns 404 in the error format.
def test_unknown_route_uses_error_format(client: TestClient) -> None:
    response = client.get("/does-not-exist")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "http_error"
    assert error["request_id"]


# A crash returns a generic 500 that keeps the request id and CORS headers.
def test_unhandled_error_keeps_request_id_and_cors() -> None:
    app = create_app()

    # A route that always crashes.
    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret detail")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get(
        "/boom", headers={"X-Request-ID": "abc123", "Origin": "http://localhost:3000"}
    )

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "abc123"
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "Something went wrong",
        "request_id": "abc123",
    }
