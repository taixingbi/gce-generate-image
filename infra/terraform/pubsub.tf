# Job queue between the Cloud Run API (publisher) and the GPU worker (subscriber).
resource "google_pubsub_topic" "jobs" {
  name = local.topic_name

  depends_on = [google_project_service.services]
}

resource "google_pubsub_subscription" "worker" {
  name  = local.subscription_name
  topic = google_pubsub_topic.jobs.id

  # Sized for Flux generation latency so a slow job is not redelivered mid-flight.
  ack_deadline_seconds       = 600
  message_retention_duration = "86400s"

  expiration_policy {
    ttl = "" # never expire
  }

  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "600s"
  }
}
