# Log-based metrics on the worker's structured JSON logs (replaces CloudWatch
# metric filters / alarms). Cloud Logging parses stdout JSON into jsonPayload.

resource "google_logging_metric" "generation_failures" {
  name   = "${local.name_prefix}-generation-failures"
  filter = "resource.type=\"gce_instance\" AND jsonPayload.event=\"generate\" AND jsonPayload.status=\"failed\""

  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
    unit        = "1"
  }

  depends_on = [google_project_service.services]
}

resource "google_logging_metric" "cuda_oom" {
  name   = "${local.name_prefix}-cuda-oom"
  filter = "resource.type=\"gce_instance\" AND jsonPayload.event=\"generate\" AND jsonPayload.status=\"cuda_oom\""

  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
    unit        = "1"
  }

  depends_on = [google_project_service.services]
}

# Alert when generation failures appear. Attach notification channels via the
# console or by extending notification_channels below.
resource "google_monitoring_alert_policy" "generation_failures" {
  display_name = "${local.name_prefix} generation failures"
  combiner     = "OR"

  conditions {
    display_name = "Generation failures > 0"

    condition_threshold {
      filter          = "metric.type=\"logging.googleapis.com/user/${google_logging_metric.generation_failures.name}\" AND resource.type=\"gce_instance\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0
      duration        = "0s"

      aggregations {
        alignment_period   = "300s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }

  notification_channels = []

  depends_on = [google_project_service.services]
}
