terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}

locals {
  name_prefix = "gce-gpu-flux"

  bucket_name          = "${local.name_prefix}-output-${var.project_id}"
  repo_name            = local.name_prefix
  topic_name           = "image-jobs"
  subscription_name    = "image-jobs-worker"
  api_service_name     = "flux-api"
  worker_instance_name = "flux-gpu-worker"

  # Model weights are staged in the bucket under this prefix (see
  # scripts/seed-model.sh). The GPU instance syncs it to the host at boot and
  # the container loads it locally instead of downloading from Hugging Face.
  model_prefix        = "models/flux-schnell"
  model_gcs_uri       = "gs://${local.bucket_name}/${local.model_prefix}"
  model_host_dir      = "/opt/models/flux-schnell"
  model_container_dir = "/models/flux-schnell"

  api_key = var.api_key != "" ? var.api_key : random_password.api_key.result
}

resource "random_password" "api_key" {
  length  = 32
  special = false
}
