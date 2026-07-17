"""GCE GPU worker.

Pulls one job at a time from Pub/Sub, runs FLUX.1-schnell on the warm GPU,
uploads the PNG to Cloud Storage, and records the result in the job-state JSON.
A background heartbeat lets the Cloud Run API's /ready reflect worker liveness.
"""

import json
import logging
import os
import threading
import time

from common import config, gcs
from worker import inference

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

_metrics_logger = logging.getLogger("worker.metrics")
_metrics_logger.propagate = False
if not _metrics_logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _metrics_logger.addHandler(_handler)
    _metrics_logger.setLevel(logging.INFO)

HEARTBEAT_INTERVAL_SECONDS = int(os.getenv("HEARTBEAT_INTERVAL_SECONDS", "30"))

# Only one generation in flight at a time (mirrors the original single-GPU
# semaphore); Pub/Sub flow control also caps outstanding messages at 1.
_gpu_lock = threading.Lock()


def _utcnow_iso() -> str:
    import datetime

    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _log_event(event: dict) -> None:
    _metrics_logger.info("%s", json.dumps(event))


def handle_job(payload: dict) -> None:
    """Process a single decoded job payload end to end.

    Kept side-effect-isolated (inference + gcs only) so it is unit-testable.
    """
    job_id = payload["job_id"]
    total_start = time.perf_counter()

    state = gcs.read_job_state(job_id) or {"job_id": job_id, "model": inference.get_model_id()}
    state["status"] = config.STATUS_PROCESSING
    state["updated_at"] = _utcnow_iso()
    gcs.write_job_state(job_id, state)

    try:
        with _gpu_lock:
            image = inference.generate_image(
                payload["prompt"],
                width=payload.get("width", 1024),
                height=payload.get("height", 1024),
                steps=payload.get("steps", 4),
                seed=payload.get("seed"),
            )
        image_key = gcs.upload_png(image, job_id)

        latency_ms = int((time.perf_counter() - total_start) * 1000)
        state.update(
            {
                "status": config.STATUS_DONE,
                "image_key": image_key,
                "latency_ms": latency_ms,
                "error": None,
                "updated_at": _utcnow_iso(),
            }
        )
        gcs.write_job_state(job_id, state)
        _log_event(
            {
                "event": "generate",
                "job_id": job_id,
                "status": config.STATUS_DONE,
                "latency_ms": latency_ms,
                "steps": payload.get("steps", 4),
            }
        )
    except Exception as exc:  # noqa: BLE001
        latency_ms = int((time.perf_counter() - total_start) * 1000)
        status = "cuda_oom" if _is_cuda_oom(exc) else config.STATUS_FAILED
        state.update(
            {
                "status": config.STATUS_FAILED,
                "error": str(exc),
                "latency_ms": latency_ms,
                "updated_at": _utcnow_iso(),
            }
        )
        try:
            gcs.write_job_state(job_id, state)
        finally:
            _log_event(
                {
                    "event": "generate",
                    "job_id": job_id,
                    "status": status,
                    "latency_ms": latency_ms,
                    "error": str(exc),
                }
            )
        logger.exception("Job failed job_id=%s", job_id)
        raise


def _is_cuda_oom(exc: BaseException) -> bool:
    try:
        import torch

        return isinstance(exc, torch.cuda.OutOfMemoryError)
    except Exception:  # noqa: BLE001
        return False


def _make_callback():
    from concurrent.futures import TimeoutError  # noqa: F401

    def callback(message) -> None:
        try:
            payload = json.loads(message.data.decode("utf-8"))
        except Exception:  # noqa: BLE001
            logger.exception("Dropping unparseable message")
            message.ack()  # poison message: drop it
            return
        try:
            handle_job(payload)
            message.ack()
        except Exception:  # noqa: BLE001
            # State already recorded as failed; ack so we don't hot-loop retry.
            message.ack()

    return callback


def _heartbeat_loop(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            gcs.write_heartbeat(
                {
                    "ts": time.time(),
                    "iso": _utcnow_iso(),
                    "model": inference.get_model_id(),
                    "ready": inference.is_ready(),
                    "load_error": inference.get_load_error(),
                }
            )
        except Exception:  # noqa: BLE001
            logger.exception("Heartbeat write failed")
        stop.wait(HEARTBEAT_INTERVAL_SECONDS)


def main() -> None:
    from google.cloud import pubsub_v1

    logger.info("Loading pipeline before consuming jobs")
    inference.load_pipeline()

    stop = threading.Event()
    hb_thread = threading.Thread(target=_heartbeat_loop, args=(stop,), daemon=True)
    hb_thread.start()

    subscriber = pubsub_v1.SubscriberClient()
    subscription_path = subscriber.subscription_path(
        config.PROJECT_ID, config.PUBSUB_SUBSCRIPTION
    )
    flow_control = pubsub_v1.types.FlowControl(max_messages=1)

    logger.info("Listening on %s", subscription_path)
    future = subscriber.subscribe(
        subscription_path, callback=_make_callback(), flow_control=flow_control
    )

    try:
        future.result()
    except KeyboardInterrupt:
        future.cancel()
        future.result()
    finally:
        stop.set()


if __name__ == "__main__":
    main()
