# Private bucket for generated images, job-state JSON, and staged model weights
# (replaces the AWS S3 output bucket).
resource "google_storage_bucket" "output" {
  name                        = local.bucket_name
  location                    = var.region
  force_destroy               = true
  uniform_bucket_level_access = true

  public_access_prevention = "enforced"

  lifecycle_rule {
    condition {
      age            = 7
      matches_prefix = ["generations/", "jobs/"]
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [google_project_service.services]
}
