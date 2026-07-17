import datetime
import json
import logging
import os
import time
import uuid
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

from app import publisher, storage
from app.schemas import (
    GenerationRequest,
    HealthResponse,
    JobEnqueuedResponse,
    JobStatusResponse,
    ReadyResponse,
)
from common import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

# Pure-JSON logger so Cloud Logging log-based metrics can use structured fields.
_metrics_logger = logging.getLogger("app.metrics")
_metrics_logger.propagate = False
if not _metrics_logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _metrics_logger.addHandler(_handler)
    _metrics_logger.setLevel(logging.INFO)

API_KEY = os.getenv("API_KEY", "")

# A worker heartbeat newer than this many seconds counts as "alive".
HEARTBEAT_MAX_AGE_SECONDS = int(os.getenv("HEARTBEAT_MAX_AGE_SECONDS", "120"))

app = FastAPI(title="gce-gpu-flux-api", version="0.1.0")


async def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY is not configured")
    if not x_api_key or x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.get("/ready", response_model=ReadyResponse)
async def ready():
    alive = _worker_alive()
    if not alive:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "worker_alive": False,
                "model": config.MODEL_ID,
            },
        )
    return ReadyResponse(status="ready", worker_alive=True, model=config.MODEL_ID)


@app.post(
    "/v1/images/generations",
    response_model=JobEnqueuedResponse,
    status_code=202,
    dependencies=[Depends(require_api_key)],
)
async def generate(body: GenerationRequest) -> JobEnqueuedResponse:
    job_id = uuid.uuid4().hex[:12]
    now = _utcnow_iso()

    state = {
        "job_id": job_id,
        "status": config.STATUS_QUEUED,
        "model": config.MODEL_ID,
        "prompt": body.prompt,
        "width": body.width,
        "height": body.height,
        "steps": body.steps,
        "seed": body.seed,
        "created_at": now,
        "updated_at": now,
        "image_key": None,
        "latency_ms": None,
        "error": None,
    }

    try:
        storage.write_job_state(job_id, state)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to write initial job state job_id=%s", job_id)
        raise HTTPException(status_code=500, detail=f"Could not enqueue job: {exc}") from exc

    try:
        publisher.publish_job(
            job_id,
            {
                "job_id": job_id,
                "prompt": body.prompt,
                "width": body.width,
                "height": body.height,
                "steps": body.steps,
                "seed": body.seed,
            },
        )
    except Exception as exc:  # noqa: BLE001
        state["status"] = config.STATUS_FAILED
        state["error"] = f"publish failed: {exc}"
        state["updated_at"] = _utcnow_iso()
        try:
            storage.write_job_state(job_id, state)
        except Exception:  # noqa: BLE001
            logger.exception("Failed to record publish failure job_id=%s", job_id)
        logger.exception("Failed to publish job job_id=%s", job_id)
        raise HTTPException(status_code=500, detail=f"Could not enqueue job: {exc}") from exc

    _log_event({"event": "enqueue", "job_id": job_id, "status": config.STATUS_QUEUED})

    return JobEnqueuedResponse(
        job_id=job_id,
        status=config.STATUS_QUEUED,
        status_url=f"/v1/images/{job_id}",
    )


@app.get(
    "/v1/images/{job_id}",
    response_model=JobStatusResponse,
    dependencies=[Depends(require_api_key)],
)
async def job_status(job_id: str) -> JobStatusResponse:
    state = storage.read_job_state(job_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Unknown job_id")

    image_url = None
    if state.get("status") == config.STATUS_DONE and state.get("image_key"):
        try:
            image_url = storage.signed_url(state["image_key"])
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to sign URL job_id=%s", job_id)
            raise HTTPException(status_code=500, detail=f"Could not sign URL: {exc}") from exc

    return JobStatusResponse(
        job_id=job_id,
        status=state.get("status", "unknown"),
        model=state.get("model", config.MODEL_ID),
        image_url=image_url,
        latency_ms=state.get("latency_ms"),
        error=state.get("error"),
    )


def _worker_alive() -> bool:
    try:
        hb = storage.read_heartbeat()
    except Exception:  # noqa: BLE001
        logger.exception("Failed to read worker heartbeat")
        return False
    if not hb or "ts" not in hb:
        return False
    age = time.time() - float(hb["ts"])
    return age <= HEARTBEAT_MAX_AGE_SECONDS


def _utcnow_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _log_event(event: dict) -> None:
    _metrics_logger.info("%s", json.dumps(event))
