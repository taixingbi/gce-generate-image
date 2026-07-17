#!/usr/bin/env bash
# GCE startup script for the Flux GPU worker.
#
# Runs on every boot (Deep Learning VM image: NVIDIA driver + Docker +
# nvidia-container-toolkit already present). Reads its configuration from the
# instance metadata set by Terraform (infra/terraform/gce_worker.tf), syncs the
# staged model from GCS, and (re)starts the worker container so a fresh boot or
# an instance reset always picks up the latest image.

set -eux

METADATA="http://metadata.google.internal/computeMetadata/v1/instance/attributes"
meta() {
  curl -s -H "Metadata-Flavor: Google" "${METADATA}/$1" || true
}

WORKER_IMAGE="$(meta worker-image)"
MODEL_GCS_URI="$(meta model-gcs-uri)"
MODEL_HOST_DIR="$(meta model-host-dir)"
MODEL_CONTAINER_DIR="$(meta model-container-dir)"
OUTPUT_BUCKET="$(meta output-bucket)"
PUBSUB_SUBSCRIPTION="$(meta pubsub-subscription)"
GCP_PROJECT="$(meta gcp-project)"
GCP_REGION="$(meta gcp-region)"
MODEL_ID="$(meta model-id)"
ENABLE_CPU_OFFLOAD="$(meta enable-cpu-offload)"

REGISTRY_HOST="${GCP_REGION}-docker.pkg.dev"

echo "==> Waiting for NVIDIA driver"
for _ in $(seq 1 60); do
  if nvidia-smi >/dev/null 2>&1; then
    break
  fi
  sleep 10
done
nvidia-smi || echo "WARNING: nvidia-smi not ready; continuing"

echo "==> Authenticating Docker to Artifact Registry"
gcloud auth configure-docker "${REGISTRY_HOST}" --quiet

echo "==> Syncing model weights from ${MODEL_GCS_URI}"
mkdir -p "${MODEL_HOST_DIR}"
if gsutil -q ls "${MODEL_GCS_URI}/**" >/dev/null 2>&1; then
  gsutil -m rsync -r "${MODEL_GCS_URI}" "${MODEL_HOST_DIR}"
  MODEL_DIR_ENV="${MODEL_CONTAINER_DIR}"
else
  echo "Model not staged in GCS yet; worker will download from Hugging Face at boot."
  MODEL_DIR_ENV=""
fi

echo "==> Pulling worker image ${WORKER_IMAGE}"
docker pull "${WORKER_IMAGE}"

echo "==> (Re)starting worker container"
docker rm -f flux-worker >/dev/null 2>&1 || true
docker run -d --name flux-worker \
  --restart unless-stopped \
  --gpus all \
  -e GCP_PROJECT="${GCP_PROJECT}" \
  -e GCP_REGION="${GCP_REGION}" \
  -e OUTPUT_BUCKET="${OUTPUT_BUCKET}" \
  -e PUBSUB_SUBSCRIPTION="${PUBSUB_SUBSCRIPTION}" \
  -e MODEL_ID="${MODEL_ID}" \
  -e MODEL_DIR="${MODEL_DIR_ENV}" \
  -e ENABLE_CPU_OFFLOAD="${ENABLE_CPU_OFFLOAD}" \
  -e HF_HOME=/models/huggingface \
  -v "${MODEL_HOST_DIR}:${MODEL_CONTAINER_DIR}" \
  -v /opt/models/huggingface:/models/huggingface \
  "${WORKER_IMAGE}"

echo "==> Worker started."
