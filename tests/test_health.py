import os
import time

os.environ["API_KEY"] = "test-key"
os.environ["OUTPUT_BUCKET"] = "test-bucket"
os.environ["GCP_PROJECT"] = "test-project"

from fastapi.testclient import TestClient

import app.main as main_module


def test_health_ok():
    with TestClient(main_module.app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


def test_ready_not_ready_when_no_heartbeat(monkeypatch):
    monkeypatch.setattr(main_module.storage, "read_heartbeat", lambda: None)
    with TestClient(main_module.app) as client:
        resp = client.get("/ready")
        assert resp.status_code == 503
        body = resp.json()
        assert body["status"] == "not_ready"
        assert body["worker_alive"] is False


def test_ready_not_ready_when_heartbeat_stale(monkeypatch):
    stale = {"ts": time.time() - 9999}
    monkeypatch.setattr(main_module.storage, "read_heartbeat", lambda: stale)
    with TestClient(main_module.app) as client:
        resp = client.get("/ready")
        assert resp.status_code == 503


def test_ready_ok_when_heartbeat_fresh(monkeypatch):
    fresh = {"ts": time.time(), "model": "black-forest-labs/FLUX.1-schnell"}
    monkeypatch.setattr(main_module.storage, "read_heartbeat", lambda: fresh)
    with TestClient(main_module.app) as client:
        resp = client.get("/ready")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ready"
        assert body["worker_alive"] is True
