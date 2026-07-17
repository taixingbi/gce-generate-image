locals {
  worker_image = "${var.region}-docker.pkg.dev/${var.project_id}/${local.repo_name}/worker:${var.image_tag}"
}

# Always-on single GPU worker = 1 warm GPU (replaces the ECS g4dn ASG with
# min=desired=max=1). automatic_restart keeps it warm across host maintenance.
resource "google_compute_instance" "worker" {
  name         = local.worker_instance_name
  machine_type = var.gpu_machine_type
  zone         = var.zone

  guest_accelerator {
    type  = var.gpu_type
    count = var.gpu_count
  }

  scheduling {
    on_host_maintenance = "TERMINATE"
    automatic_restart   = true
    preemptible         = false
  }

  boot_disk {
    initialize_params {
      image = "${var.boot_image_project}/${var.boot_image_family}"
      size  = var.worker_disk_gb
      type  = "pd-balanced"
    }
  }

  network_interface {
    network = "default"
    access_config {} # ephemeral public IP for HF/Docker pulls
  }

  service_account {
    email  = google_service_account.worker.email
    scopes = ["cloud-platform"]
  }

  metadata = {
    install-nvidia-driver = "True"
    google-logging-enabled = "true"

    # Consumed by scripts/startup-worker.sh (read from the metadata server).
    worker-image         = local.worker_image
    model-gcs-uri        = local.model_gcs_uri
    model-host-dir       = local.model_host_dir
    model-container-dir  = local.model_container_dir
    output-bucket        = google_storage_bucket.output.name
    pubsub-subscription  = google_pubsub_subscription.worker.name
    gcp-project          = var.project_id
    gcp-region           = var.region
    model-id             = "black-forest-labs/FLUX.1-schnell"
    enable-cpu-offload   = var.enable_cpu_offload ? "1" : "0"
  }

  metadata_startup_script = file("${path.module}/../../scripts/startup-worker.sh")

  labels = {
    project = local.name_prefix
    role    = "gpu-worker"
  }

  depends_on = [
    google_project_service.services,
    google_artifact_registry_repository.app,
  ]
}
