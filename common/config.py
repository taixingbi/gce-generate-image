"""Shared configuration read from the environment.

Both the Cloud Run API and the GCE worker import from here so the job-state
layout, bucket, and Pub/Sub names stay in sync across the two processes.
"""

import os

# GCP project / region.
PROJECT_ID = os.getenv("GCP_PROJECT", "")
REGION = os.getenv("GCP_REGION", "us-central1")

# Cloud Storage bucket for generated images, job state JSON, and staged weights.
OUTPUT_BUCKET = os.getenv("OUTPUT_BUCKET", "")

# Object-key prefixes inside the bucket.
JOBS_PREFIX = os.getenv("JOBS_PREFIX", "jobs")
IMAGES_PREFIX = os.getenv("IMAGES_PREFIX", "generations")
HEARTBEAT_KEY = os.getenv("HEARTBEAT_KEY", "worker/heartbeat.json")

# Pub/Sub topic (published by the API) and subscription (pulled by the worker).
PUBSUB_TOPIC = os.getenv("PUBSUB_TOPIC", "image-jobs")
PUBSUB_SUBSCRIPTION = os.getenv("PUBSUB_SUBSCRIPTION", "image-jobs-worker")

# How long a signed download URL stays valid.
SIGNED_URL_EXPIRES_SECONDS = int(os.getenv("SIGNED_URL_EXPIRES_SECONDS", "3600"))

# Model configuration (worker side).
MODEL_ID = os.getenv("MODEL_ID", "black-forest-labs/FLUX.1-schnell")
MODEL_DIR = os.getenv("MODEL_DIR", "")

# Job status values.
STATUS_QUEUED = "queued"
STATUS_PROCESSING = "processing"
STATUS_DONE = "done"
STATUS_FAILED = "failed"


def job_key(job_id: str) -> str:
    return f"{JOBS_PREFIX}/{job_id}.json"


def image_key(job_id: str) -> str:
    return f"{IMAGES_PREFIX}/{job_id}.png"
