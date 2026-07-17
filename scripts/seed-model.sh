#!/usr/bin/env bash
# Download the FLUX.1-schnell weights from Hugging Face and stage them in Cloud
# Storage so the GPU worker loads the model locally instead of pulling from the
# Hub on every boot.
#
# Run this ONCE (from a machine with internet + gcloud credentials) after
# `terraform apply`, or any time you change MODEL_ID.
#
# Usage:
#   ./scripts/seed-model.sh                 # bucket from terraform output
#   ./scripts/seed-model.sh <bucket>        # explicit bucket
#   MODEL_ID=black-forest-labs/FLUX.1-schnell ./scripts/seed-model.sh <bucket>
#
# Requires: gcloud/gsutil, python3. huggingface_hub is installed into an
# isolated virtualenv (avoids PEP 668 "externally-managed-environment").

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF_DIR="${ROOT_DIR}/infra/terraform"
MODEL_ID="${MODEL_ID:-black-forest-labs/FLUX.1-schnell}"
MODEL_PREFIX="${MODEL_PREFIX:-models/flux-schnell}"
LOCAL_DIR="${LOCAL_DIR:-${ROOT_DIR}/.model-cache/flux-schnell}"
VENV_DIR="${VENV_DIR:-${ROOT_DIR}/.venv-seed}"

need() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Missing required command: $1" >&2
    exit 1
  }
}

need gsutil
need python3

BUCKET="${1:-}"
if [[ -z "${BUCKET}" ]]; then
  if [[ -d "${TF_DIR}/.terraform" ]]; then
    BUCKET="$(terraform -chdir="${TF_DIR}" output -raw output_bucket 2>/dev/null || true)"
  fi
fi
if [[ -z "${BUCKET}" ]]; then
  echo "Could not determine target bucket. Pass it explicitly:" >&2
  echo "  ./scripts/seed-model.sh <bucket>" >&2
  exit 1
fi

DEST="gs://${BUCKET}/${MODEL_PREFIX}"

echo "==> Model: ${MODEL_ID}"
echo "==> Local: ${LOCAL_DIR}"
echo "==> Dest:  ${DEST}"

if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  echo "==> Creating virtualenv at ${VENV_DIR}"
  python3 -m venv "${VENV_DIR}"
fi
VENV_PY="${VENV_DIR}/bin/python"

if ! "${VENV_PY}" -c "import huggingface_hub" >/dev/null 2>&1; then
  echo "==> Installing huggingface_hub into venv"
  "${VENV_PY}" -m pip install --quiet --upgrade pip huggingface_hub
fi

# Fetch the diffusers layout (configs, tokenizers, and bf16 safetensors).
# Set FULL_DOWNLOAD=1 to mirror the entire repo instead.
echo "==> Downloading snapshot from Hugging Face"
FULL_DOWNLOAD="${FULL_DOWNLOAD:-0}" "${VENV_PY}" - "$MODEL_ID" "$LOCAL_DIR" <<'PY'
import os
import sys
from huggingface_hub import snapshot_download

repo_id, local_dir = sys.argv[1], sys.argv[2]

kwargs = {"repo_id": repo_id, "local_dir": local_dir}
if os.environ.get("FULL_DOWNLOAD") != "1":
    kwargs["allow_patterns"] = [
        "*.json",
        "*/*.json",
        "*/*.txt",
        "*/*.model",
        "*.safetensors",
        "*/*.safetensors",
    ]

path = snapshot_download(**kwargs)
print(f"downloaded to {path}")
PY

echo "==> Syncing to ${DEST}"
gsutil -m rsync -r "${LOCAL_DIR}" "${DEST}"

echo
echo "Done. Model staged at ${DEST}"
echo "New/reset GPU instances sync it to the model host dir at boot."
echo "If the instance is already running, reset it to re-run the startup script:"
echo "  gcloud compute instances reset <worker> --zone <zone>"
