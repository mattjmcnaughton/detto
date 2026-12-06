"""Smoke test for the e2e suite: the app starts with its full lifespan."""

from fastapi.testclient import TestClient

from detto.app import app


def test_app_starts_and_answers_health() -> None:
    with TestClient(app) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
