"""HTTP API, run against the model trained by the session fixture."""

import pytest
from fastapi.testclient import TestClient

from src.api import service

HEALTHY = {"type": "M", "air": 300.0, "process": 310.0, "rpm": 1500, "torque": 40.0, "wear": 60}
OVERSTRAINED = {"type": "L", "air": 300.5, "process": 310.5, "rpm": 1380, "torque": 65.0, "wear": 230}


@pytest.fixture
def client(trained_artifacts, tmp_path, monkeypatch):
    config, _ = trained_artifacts
    monkeypatch.setenv("MODEL_PATH", str(config.artifacts_dir / "model.joblib"))
    monkeypatch.setenv("DB_PATH", str(tmp_path / "history.db"))
    monkeypatch.setenv("API_KEY", "test-key")
    service.load_bundle.cache_clear()

    from src.api.app import app

    with TestClient(app, headers={"X-API-Key": "test-key"}) as test_client:
        yield test_client
    service.load_bundle.cache_clear()


def test_health_and_ready(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/ready").json()["ready"] is True


def test_api_key_is_enforced(client):
    response = client.post("/predict", json=HEALTHY, headers={"X-API-Key": "wrong"})
    assert response.status_code == 401


def test_predict_returns_explained_result(client):
    body = client.post("/predict", json=OVERSTRAINED).json()
    assert 0 <= body["probability"] <= 1
    assert body["risk_level"] in {"low", "elevated", "high", "critical"}
    assert len(body["drivers"]) == 6
    assert body["alert"] == (body["probability"] >= body["threshold"])


def test_overstrain_scores_higher_than_healthy(client):
    healthy = client.post("/predict", json=HEALTHY).json()["probability"]
    stressed = client.post("/predict", json=OVERSTRAINED).json()["probability"]
    assert stressed > healthy


def test_invalid_input_is_rejected(client):
    assert client.post("/predict", json={**HEALTHY, "type": "X"}).status_code == 422
    assert client.post("/predict", json={**HEALTHY, "torque": -1}).status_code == 422
    assert client.post("/predict", json={**HEALTHY, "extra": 1}).status_code == 422


def test_batch_history_and_monitor(client):
    response = client.post("/batch", json={"readings": [HEALTHY] * 35})
    assert response.status_code == 200 and len(response.json()) == 35

    assert len(client.get("/history?limit=10").json()) == 10
    drift = client.get("/monitor").json()
    assert drift["sample_count"] == 35
    assert len(drift["features"]) == 5


def test_report_endpoint(client):
    report = client.get("/report").json()
    assert len(report["steps"]) == 6
    assert client.get("/metrics").json()["selected_model"]
