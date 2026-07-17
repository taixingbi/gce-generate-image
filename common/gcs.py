"""Cloud Storage helpers shared by the API and the worker.

Responsibilities:
- read/write job-state JSON documents (the async job "database" is just the
  bucket, mirroring the MVP simplicity of the original S3-only design)
- upload generated PNGs
- mint V4 signed download URLs without a service-account key file, using the
  default credentials + IAM ``signBlob`` (works on Cloud Run and GCE where only
  an attached service account is available)
"""

import datetime
import io
import json
import logging
from typing import Any, Optional

from google.cloud import storage

from common import config

logger = logging.getLogger(__name__)

_client: Optional[storage.Client] = None


def _storage_client() -> storage.Client:
    global _client
    if _client is None:
        _client = storage.Client(project=config.PROJECT_ID or None)
    return _client


def _bucket(bucket: Optional[str] = None):
    name = bucket or config.OUTPUT_BUCKET
    if not name:
        raise RuntimeError("OUTPUT_BUCKET is not configured")
    return _storage_client().bucket(name)


def write_job_state(job_id: str, state: dict[str, Any], bucket: Optional[str] = None) -> None:
    """Write (overwrite) the JSON state document for a job."""
    blob = _bucket(bucket).blob(config.job_key(job_id))
    blob.cache_control = "no-store"
    blob.upload_from_string(
        json.dumps(state),
        content_type="application/json",
    )
    logger.info("job_state_write job_id=%s status=%s", job_id, state.get("status"))


def read_job_state(job_id: str, bucket: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Return the JSON state document for a job, or None if it does not exist."""
    blob = _bucket(bucket).blob(config.job_key(job_id))
    if not blob.exists():
        return None
    return json.loads(blob.download_as_bytes())


def upload_png(image, job_id: str, bucket: Optional[str] = None) -> str:
    """Upload a PIL image as PNG and return the object key."""
    key = config.image_key(job_id)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)

    blob = _bucket(bucket).blob(key)
    blob.upload_from_string(buffer.getvalue(), content_type="image/png")
    logger.info("gcs_upload bucket=%s key=%s", bucket or config.OUTPUT_BUCKET, key)
    return key


def signed_url(key: str, bucket: Optional[str] = None) -> str:
    """Create a V4 signed GET URL for an object using IAM-based signing.

    Relies on the attached service account having the
    ``iam.serviceAccounts.signBlob`` permission (roles/iam.serviceAccountTokenCreator
    on itself).
    """
    import google.auth
    from google.auth.transport import requests as gauth_requests

    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    credentials.refresh(gauth_requests.Request())

    service_account_email = getattr(credentials, "service_account_email", None)
    blob = _bucket(bucket).blob(key)
    return blob.generate_signed_url(
        version="v4",
        expiration=datetime.timedelta(seconds=config.SIGNED_URL_EXPIRES_SECONDS),
        method="GET",
        service_account_email=service_account_email,
        access_token=credentials.token,
    )


def write_heartbeat(payload: dict[str, Any], bucket: Optional[str] = None) -> None:
    blob = _bucket(bucket).blob(config.HEARTBEAT_KEY)
    blob.cache_control = "no-store"
    blob.upload_from_string(json.dumps(payload), content_type="application/json")


def read_heartbeat(bucket: Optional[str] = None) -> Optional[dict[str, Any]]:
    blob = _bucket(bucket).blob(config.HEARTBEAT_KEY)
    if not blob.exists():
        return None
    return json.loads(blob.download_as_bytes())
