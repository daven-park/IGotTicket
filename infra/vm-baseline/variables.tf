variable "project_id" {
  description = "GCP project ID where the baseline VM will be created."
  type        = string
}

variable "region" {
  description = "GCP region for network resources."
  type        = string
  default     = "asia-northeast3"
}

variable "zone" {
  description = "GCP zone for the VM."
  type        = string
  default     = "asia-northeast3-a"
}

variable "name_prefix" {
  description = "Prefix used for baseline VM resources."
  type        = string
  default     = "ticketing-vm-baseline"
}

variable "machine_type" {
  description = "Minimal VM type for the first bottleneck experiment."
  type        = string
  default     = "e2-micro"
}

variable "boot_disk_size_gb" {
  description = "Boot disk size in GB."
  type        = number
  default     = 20
}

variable "ssh_source_ranges" {
  description = "CIDR ranges allowed to access SSH. Replace the default with your public IP for safer operation."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "app_source_ranges" {
  description = "CIDR ranges allowed to access frontend and backend app ports."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "app_repo_url" {
  description = "Optional HTTPS Git repository URL cloned by the VM startup script. Leave empty to provision infrastructure only."
  type        = string
  default     = ""
}

variable "app_repo_ref" {
  description = "Branch or tag to clone when app_repo_url is set."
  type        = string
  default     = "main"
}

variable "db_name" {
  description = "PostgreSQL database name used by docker-compose."
  type        = string
  default     = "ticketing"
}

variable "db_username" {
  description = "PostgreSQL username used by docker-compose."
  type        = string
  default     = "ticketing"
}

variable "db_password" {
  description = "PostgreSQL password used by docker-compose."
  type        = string
  default     = "ticketing"
  sensitive   = true
}

variable "redis_password" {
  description = "Redis password used by docker-compose."
  type        = string
  default     = "ticketing"
  sensitive   = true
}

variable "labels" {
  description = "Labels applied to created resources."
  type        = map(string)
  default = {
    app   = "virtual-room"
    stage = "vm-baseline"
  }
}

variable "github_actions_service_account_email" {
  description = "Email of the GitHub Actions service account."
  type        = string
  default     = ""
}
