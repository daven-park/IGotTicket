terraform {
  required_version = ">= 1.6.0"
  backend "gcs" {}
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}
provider "google" {
  project = var.project_id
  region  = "asia-northeast3"
  zone    = "asia-northeast3-a"
}
variable "project_id" { type = string }
variable "admin_cidrs" {
  description = "Public IPv4 /32 addresses allowed to reach the Kubernetes API."
  type        = set(string)
  validation {
    condition     = length(var.admin_cidrs) > 0 && alltrue([for cidr in var.admin_cidrs : can(cidrnetmask(cidr)) && endswith(cidr, "/32")])
    error_message = "Provide at least one valid administrator public IPv4 /32; broad public access is not allowed."
  }
}
variable "machine_type" {
  type    = string
  default = "e2-standard-2"
}
variable "deletion_protection" {
  type    = bool
  default = true
}
module "network" {
  source     = "../../modules/network"
  project_id = var.project_id
  region     = "asia-northeast3"
  name       = "virtual-room-dev"
}
module "gke" {
  source              = "../../modules/gke"
  project_id          = var.project_id
  zone                = "asia-northeast3-a"
  name                = "virtual-room-dev"
  network_id          = module.network.network_id
  subnetwork_id       = module.network.subnetwork_id
  admin_cidrs         = var.admin_cidrs
  machine_type        = var.machine_type
  deletion_protection = var.deletion_protection
  depends_on          = [module.network]
}
module "managed_data" {
  source     = "../../modules/managed-data"
  project_id = var.project_id
  region     = "asia-northeast3"
  zone       = "asia-northeast3-a"
  name       = "virtual-room-dev"
  network_id = module.network.network_id
  depends_on = [module.network]
}
output "get_credentials_command" {
  value = "gcloud container clusters get-credentials ${module.gke.cluster_name} --zone asia-northeast3-a --project ${var.project_id}"
}
output "node_service_account" { value = module.gke.node_service_account }
output "cloud_sql_instance" { value = module.managed_data.cloud_sql_instance }
output "cloud_sql_private_ip" { value = module.managed_data.cloud_sql_private_ip }
output "redis_host" { value = module.managed_data.redis_host }
output "redis_port" { value = module.managed_data.redis_port }
output "monitoring_dashboard_url" {
  value = "https://console.cloud.google.com/monitoring/dashboards/custom/${element(split("/", google_monitoring_dashboard.gke_load_test.id), 3)}?project=${var.project_id}"
}
