"""Smoke tests for the EchoSEO FastAPI application."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_check_returns_ok() -> None:
    """Health endpoint must report ok status and service metadata."""
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "echo-seo-api",
        "version": "0.1.0",
    }
