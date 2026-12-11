from fastapi.testclient import TestClient
from vista_api.main import app


def test_health_ok():
    res = TestClient(app).get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
