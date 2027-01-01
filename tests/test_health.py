"""Smoke test. Requires DATABASE_URL to be set (app.config.Settings is
required at import time) — point it at a throwaway local/test Postgres
database before running `pytest`.
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
