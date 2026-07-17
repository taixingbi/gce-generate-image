"""API-facing storage surface (thin wrapper over common.gcs).

Kept as its own module so the Cloud Run API imports a stable, small surface and
tests can monkeypatch it without touching the worker code path.
"""

from common.gcs import (  # noqa: F401
    read_heartbeat,
    read_job_state,
    signed_url,
    write_job_state,
)
