# Service account for the Cloud Run API (publishes jobs, reads/writes job state,
# signs download URLs).
resource "google_service_account" "api" {
  account_id   = "${local.name_prefix}-api"
  display_name = "Flux API (Cloud Run)"

  depends_on = [google_project_service.services]
}

# Service account for the GPU worker (subscribes to jobs, uploads images/state).
resource "google_service_account" "worker" {
  account_id   = "${local.name_prefix}-worker"
  display_name = "Flux GPU worker (GCE)"

  depends_on = [google_project_service.services]
}

# --- API permissions ---
resource "google_pubsub_topic_iam_member" "api_publisher" {
  topic  = google_pubsub_topic.jobs.id
  role   = "roles/pubsub.publisher"
  member = "serviceAccount:${google_service_account.api.email}"
}

resource "google_storage_bucket_iam_member" "api_object_admin" {
  bucket = google_storage_bucket.output.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.api.email}"
}

# Allow the API SA to mint V4 signed URLs via IAM signBlob (no key file).
resource "google_service_account_iam_member" "api_token_creator" {
  service_account_id = google_service_account.api.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "serviceAccount:${google_service_account.api.email}"
}

# --- Worker permissions ---
resource "google_pubsub_subscription_iam_member" "worker_subscriber" {
  subscription = google_pubsub_subscription.worker.id
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_service_account.worker.email}"
}

resource "google_storage_bucket_iam_member" "worker_object_admin" {
  bucket = google_storage_bucket.output.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.worker.email}"
}
