variable "project_id" {
  description = "GCP project ID that owns the Phase 6 infrastructure."
  type        = string
}

variable "region" {
  description = "Default region for regional bootstrap resources."
  type        = string
  default     = "asia-northeast3"
}

variable "state_bucket_name" {
  description = "Globally unique GCS bucket name for Terraform remote state."
  type        = string
}

variable "required_services" {
  description = "APIs required by the Phase 6 GKE platform and its managed dependencies."
  type        = set(string)
  default = [
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "compute.googleapis.com",
    "container.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
    "redis.googleapis.com",
    "secretmanager.googleapis.com",
    "servicenetworking.googleapis.com",
    "sqladmin.googleapis.com",
    "storage.googleapis.com",
  ]
}
