"""Pub/Sub publishing for the Cloud Run API."""

import json
import logging
from typing import Any, Optional

from google.cloud import pubsub_v1

from common import config

logger = logging.getLogger(__name__)

_publisher: Optional[pubsub_v1.PublisherClient] = None


def _client() -> pubsub_v1.PublisherClient:
    global _publisher
    if _publisher is None:
        _publisher = pubsub_v1.PublisherClient()
    return _publisher


def _topic_path() -> str:
    if not config.PROJECT_ID:
        raise RuntimeError("GCP_PROJECT is not configured")
    return _client().topic_path(config.PROJECT_ID, config.PUBSUB_TOPIC)


def publish_job(job_id: str, payload: dict[str, Any]) -> str:
    """Publish a generation job. Returns the Pub/Sub message id."""
    data = json.dumps(payload).encode("utf-8")
    future = _client().publish(_topic_path(), data=data, job_id=job_id)
    message_id = future.result(timeout=30)
    logger.info("pubsub_publish job_id=%s message_id=%s", job_id, message_id)
    return message_id
