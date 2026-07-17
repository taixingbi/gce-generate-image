#!/usr/bin/env bash
# Tear down all gce-gpu-flux GCP resources created by Terraform.
#
# Usage:
#   ./scripts/destroy-all.sh           # interactive confirm
#   ./scripts/destroy-all.sh --yes     # no prompt
#   FORCE=1 ./scripts/destroy-all.sh   # same as --yes
#
# Requires: gcloud/gsutil, terraform, and credentials for the target project.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF_DIR="${ROOT_DIR}/infra/terraform"
YES=0

for arg in "$@"; do
  case "$arg" in
    -y|--yes) YES=1 ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown argument: $arg" >&2
      exit 1
      ;;
  esac
done

if [[ "${FORCE:-0}" == "1" ]]; then
  YES=1
fi

need() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Missing required command: $1" >&2
    exit 1
  }
}

need gsutil
need terraform

echo "==> Terraform dir: ${TF_DIR}"

if [[ ! -d "${TF_DIR}" ]]; then
  echo "Terraform directory not found: ${TF_DIR}" >&2
  exit 1
fi

cd "${TF_DIR}"

if [[ ! -d .terraform ]]; then
  echo "==> terraform init"
  terraform init -input=false
fi

BUCKET="$(terraform output -raw output_bucket 2>/dev/null || true)"

echo
echo "This will DESTROY:"
echo "  - Terraform stack in ${TF_DIR}"
echo "  - Cloud Run API, Pub/Sub topic/subscription"
echo "  - GCE L4 GPU worker instance"
echo "  - Cloud Storage bucket (emptied first)"
echo "  - Artifact Registry repo, service accounts, log metrics/alerts"
echo

if [[ "${YES}" != "1" ]]; then
  read -r -p "Type 'destroy' to continue: " CONFIRM
  if [[ "${CONFIRM}" != "destroy" ]]; then
    echo "Aborted."
    exit 1
  fi
fi

# Empty the bucket so terraform destroy does not fail on non-empty bucket.
# (force_destroy=true also covers this, but emptying first is faster/safer.)
if [[ -n "${BUCKET}" ]]; then
  if gsutil ls "gs://${BUCKET}" >/dev/null 2>&1; then
    echo "==> Emptying gs://${BUCKET}"
    gsutil -m rm -r "gs://${BUCKET}/**" >/dev/null 2>&1 || true
  fi
fi

echo "==> terraform destroy"
terraform destroy -auto-approve -input=false

echo
echo "Done. All Terraform-managed gce-gpu-flux resources should be gone."
echo "Note: local Docker images and GitHub Actions history are not removed."
