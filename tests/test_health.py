from fastapi.testclient import TestClient

from backend.app import app


def test_health():
    assert TestClient(app).get("/api/health").json() == {"ok": True}
