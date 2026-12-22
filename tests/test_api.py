from datetime import datetime, timezone

from fastapi.testclient import TestClient

from anomlytic.api.app import app


def test_health_endpoint():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ingest_rejects_invalid_metrics():
    response = TestClient(app).post("/ingest", json={
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "host": "test",
        "metrics": {"cpu_percent": 101, "memory_percent": 10, "disk_percent": 10},
    })
    assert response.status_code == 422
