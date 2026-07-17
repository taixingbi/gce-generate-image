# Docker registry (replaces AWS ECR).
resource "google_artifact_registry_repository" "app" {
  location      = var.region
  repository_id = local.repo_name
  format        = "DOCKER"
  description   = "Images for the Flux API and GPU worker"

  depends_on = [google_project_service.services]
}
