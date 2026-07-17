variable "project_id" {
  description = "GCP project ID"
  type        = string
}

variable "region" {
  description = "GCP region"
  type        = string
  default     = "us-central1"
}

variable "zone" {
  description = "GCP zone for the GPU worker (must have L4 availability)"
  type        = string
  default     = "us-central1-a"
}

variable "gpu_machine_type" {
  description = "GCE machine type for the GPU worker"
  type        = string
  default     = "g2-standard-4"
}

variable "gpu_type" {
  description = "Guest accelerator type"
  type        = string
  default     = "nvidia-l4"
}

variable "gpu_count" {
  description = "Number of GPUs attached to the worker"
  type        = number
  default     = 1
}

variable "worker_disk_gb" {
  description = "Boot disk size for the worker (holds model weights + images)"
  type        = number
  default     = 200
}

variable "image_tag" {
  description = "Container image tag to deploy for both API and worker"
  type        = string
  default     = "latest"
}

variable "boot_image_project" {
  description = "Image project for the worker boot disk (Deep Learning VM has NVIDIA drivers + Docker preinstalled)"
  type        = string
  default     = "deeplearning-platform-release"
}

variable "boot_image_family" {
  description = "Image family for the worker boot disk. Update if deprecated."
  type        = string
  default     = "common-cu123-debian-11"
}

variable "enable_cpu_offload" {
  description = "Enable Flux model CPU offload on the worker (needed to fit L4 24GB VRAM)"
  type        = bool
  default     = true
}

variable "api_key" {
  description = "Static API key for X-API-Key header. Leave empty to auto-generate."
  type        = string
  default     = ""
  sensitive   = true
}
