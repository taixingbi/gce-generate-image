import os

os.environ["OUTPUT_BUCKET"] = "test-bucket"
os.environ["GCP_PROJECT"] = "test-project"

import pytest
from PIL import Image

from common import config
import worker.worker as worker_module


def _fake_image() -> Image.Image:
    return Image.new("RGB", (64, 64), color=(10, 20, 30))


def _install_state_capture(monkeypatch):
    states = {}

    def fake_read(job_id):
        return states.get(job_id, {"job_id": job_id})

    def fake_write(job_id, state):
        states[job_id] = dict(state)

    monkeypatch.setattr(worker_module.gcs, "read_job_state", fake_read)
    monkeypatch.setattr(worker_module.gcs, "write_job_state", fake_write)
    return states


def test_handle_job_success(monkeypatch):
    states = _install_state_capture(monkeypatch)
    monkeypatch.setattr(worker_module.inference, "get_model_id", lambda: "flux")
    monkeypatch.setattr(
        worker_module.inference,
        "generate_image",
        lambda *a, **k: _fake_image(),
    )
    monkeypatch.setattr(
        worker_module.gcs,
        "upload_png",
        lambda image, job_id: f"generations/{job_id}.png",
    )

    worker_module.handle_job(
        {"job_id": "job1", "prompt": "a cat", "width": 1024, "height": 1024, "steps": 4}
    )

    final = states["job1"]
    assert final["status"] == config.STATUS_DONE
    assert final["image_key"] == "generations/job1.png"
    assert final["latency_ms"] >= 0


def test_handle_job_failure_marks_failed(monkeypatch):
    states = _install_state_capture(monkeypatch)
    monkeypatch.setattr(worker_module.inference, "get_model_id", lambda: "flux")

    def boom(*a, **k):
        raise RuntimeError("inference exploded")

    monkeypatch.setattr(worker_module.inference, "generate_image", boom)

    with pytest.raises(RuntimeError):
        worker_module.handle_job({"job_id": "job2", "prompt": "boom"})

    final = states["job2"]
    assert final["status"] == config.STATUS_FAILED
    assert "inference exploded" in final["error"]
