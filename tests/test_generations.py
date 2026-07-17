import os

os.environ["API_KEY"] = "test-key"
os.environ["OUTPUT_BUCKET"] = "test-bucket"
os.environ["GCP_PROJECT"] = "test-project"

from fastapi.testclient import TestClient

import app.main as main_module
from common import config


def test_generate_requires_api_key():
    with TestClient(main_module.app) as client:
        resp = client.post("/v1/images/generations", json={"prompt": "a cat"})
        assert resp.status_code == 401


def test_generate_enqueues_job(monkeypatch):
    written = {}
    published = {}

    def fake_write(job_id, state):
        written[job_id] = state

    def fake_publish(job_id, payload):
        published[job_id] = payload
        return "msg-1"

    monkeypatch.setattr(main_module.storage, "write_job_state", fake_write)
    monkeypatch.setattr(main_module.publisher, "publish_job", fake_publish)

    with TestClient(main_module.app) as client:
        resp = client.post(
            "/v1/images/generations",
            json={"prompt": "A futuristic GPU data center at night", "seed": 42},
            headers={"X-API-Key": "test-key"},
        )
        assert resp.status_code == 202
        body = resp.json()
        job_id = body["job_id"]
        assert body["status"] == config.STATUS_QUEUED
        assert body["status_url"] == f"/v1/images/{job_id}"
        assert job_id in written
        assert written[job_id]["status"] == config.STATUS_QUEUED
        assert published[job_id]["prompt"].startswith("A futuristic")


def test_generate_publish_failure_marks_failed(monkeypatch):
    states = {}

    def fake_write(job_id, state):
        states[job_id] = dict(state)

    def boom(job_id, payload):
        raise RuntimeError("pubsub down")

    monkeypatch.setattr(main_module.storage, "write_job_state", fake_write)
    monkeypatch.setattr(main_module.publisher, "publish_job", boom)

    with TestClient(main_module.app) as client:
        resp = client.post(
            "/v1/images/generations",
            json={"prompt": "will fail"},
            headers={"X-API-Key": "test-key"},
        )
        assert resp.status_code == 500
        # The last recorded state should be failed.
        assert any(s["status"] == config.STATUS_FAILED for s in states.values())


def test_job_status_not_found(monkeypatch):
    monkeypatch.setattr(main_module.storage, "read_job_state", lambda job_id: None)
    with TestClient(main_module.app) as client:
        resp = client.get("/v1/images/nope", headers={"X-API-Key": "test-key"})
        assert resp.status_code == 404


def test_job_status_queued(monkeypatch):
    monkeypatch.setattr(
        main_module.storage,
        "read_job_state",
        lambda job_id: {
            "job_id": job_id,
            "status": config.STATUS_QUEUED,
            "model": "black-forest-labs/FLUX.1-schnell",
        },
    )
    with TestClient(main_module.app) as client:
        resp = client.get("/v1/images/abc", headers={"X-API-Key": "test-key"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == config.STATUS_QUEUED
        assert body["image_url"] is None


def test_job_status_done_returns_signed_url(monkeypatch):
    monkeypatch.setattr(
        main_module.storage,
        "read_job_state",
        lambda job_id: {
            "job_id": job_id,
            "status": config.STATUS_DONE,
            "model": "black-forest-labs/FLUX.1-schnell",
            "image_key": f"generations/{job_id}.png",
            "latency_ms": 1234,
        },
    )
    monkeypatch.setattr(
        main_module.storage,
        "signed_url",
        lambda key: f"https://signed.example.com/{key}",
    )
    with TestClient(main_module.app) as client:
        resp = client.get("/v1/images/xyz", headers={"X-API-Key": "test-key"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == config.STATUS_DONE
        assert body["image_url"] == "https://signed.example.com/generations/xyz.png"
        assert body["latency_ms"] == 1234
