locals {
  api_image = "${var.region}-docker.pkg.dev/${var.project_id}/${local.repo_name}/api:${var.image_tag}"
}

# Public API (replaces the ALB + the API half of the ECS service).
resource "google_cloud_run_v2_service" "api" {
  name     = local.api_service_name
  location = var.region

  deletion_protection = false

  template {
    service_account = google_service_account.api.email

    scaling {
      min_instance_count = 0
      max_instance_count = 5
    }

    containers {
      image = local.api_image

      ports {
        container_port = 8080
      }

      env {
        name  = "API_KEY"
        value = local.api_key
      }
      env {
        name  = "OUTPUT_BUCKET"
        value = google_storage_bucket.output.name
      }
      env {
        name  = "GCP_PROJECT"
        value = var.project_id
      }
      env {
        name  = "GCP_REGION"
        value = var.region
      }
      env {
        name  = "PUBSUB_TOPIC"
        value = google_pubsub_topic.jobs.name
      }
      env {
        name  = "MODEL_ID"
        value = "black-forest-labs/FLUX.1-schnell"
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
    }
  }

  depends_on = [google_project_service.services]
}

# Auth is enforced in-app via X-API-Key, so allow unauthenticated invocation.
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.api.name
  location = google_cloud_run_v2_service.api.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}
