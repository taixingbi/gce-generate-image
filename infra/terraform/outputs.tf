output "api_url" {
  description = "Base URL for the Cloud Run API"
  value       = google_cloud_run_v2_service.api.uri
}

output "artifact_registry" {
  description = "Artifact Registry Docker repo path"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${local.repo_name}"
}

output "output_bucket" {
  description = "Cloud Storage output bucket name"
  value       = google_storage_bucket.output.name
}

output "model_gcs_uri" {
  description = "GCS URI where model weights are staged (see scripts/seed-model.sh)"
  value       = local.model_gcs_uri
}

output "pubsub_topic" {
  description = "Pub/Sub topic name"
  value       = google_pubsub_topic.jobs.name
}

output "pubsub_subscription" {
  description = "Pub/Sub subscription name"
  value       = google_pubsub_subscription.worker.name
}

output "worker_instance" {
  description = "GCE GPU worker instance name"
  value       = google_compute_instance.worker.name
}

output "worker_zone" {
  description = "GCE GPU worker zone"
  value       = var.zone
}

output "api_service_account" {
  description = "Cloud Run API service account email"
  value       = google_service_account.api.email
}

output "worker_service_account" {
  description = "GPU worker service account email"
  value       = google_service_account.worker.email
}

output "api_key" {
  description = "API key for the X-API-Key header"
  value       = local.api_key
  sensitive   = true
}
