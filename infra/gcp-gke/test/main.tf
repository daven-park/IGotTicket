terraform {
  required_version = "~> 1.9.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "= 6.50.0"
    }
  }
  backend "gcs" {
    bucket = "igotticket-516502-gke-test-tfstate"
    prefix = "gke"
  }
}

provider "google" {
  project = "igotticket-516502"
  region  = "asia-northeast3"
  zone    = "asia-northeast3-a"
}

variable "operator_cidr" {
  type        = string
  description = "Current operator public IPv4 /32. Never use an unrestricted API endpoint."
  validation {
    condition     = can(cidrhost(var.operator_cidr, 0)) && endswith(var.operator_cidr, "/32")
    error_message = "A single operator IPv4 /32 is required."
  }
}
variable "cluster_version" {
  type        = string
  description = "Reviewed currently supported GKE regular-channel version."
  validation {
    condition     = can(regex("^1\\.[0-9]+\\.[0-9]+-gke\\.[0-9]+$", var.cluster_version))
    error_message = "Use a currently supported explicit GKE version."
  }
}
variable "schedule_enabled" {
  type        = bool
  default     = false
  description = "Enable only after cutover and node 0-to-1 recovery verification."
}

resource "google_compute_network" "test" {
  name                    = "vr-test-gke"
  auto_create_subnetworks = false
}
resource "google_compute_subnetwork" "test" {
  name                     = "vr-test-gke"
  ip_cidr_range            = "10.40.0.0/24"
  network                  = google_compute_network.test.id
  private_ip_google_access = true
  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = "10.41.0.0/20"
  }
  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = "10.42.0.0/24"
  }
}
resource "google_compute_address" "edge" {
  name         = "vr-test-gke-ip"
  address_type = "EXTERNAL"
  network_tier = "PREMIUM"
}
resource "google_service_account" "nodes" {
  account_id   = "vr-test-gke-nodes"
  display_name = "GKE test nodes, no application secret access"
}
resource "google_project_iam_member" "nodes" {
  project = "igotticket-516502"
  role    = "roles/container.defaultNodeServiceAccount"
  member  = "serviceAccount:${google_service_account.nodes.email}"
}
resource "google_artifact_registry_repository_iam_member" "images" {
  location   = "asia-northeast3"
  repository = "vr-test"
  role       = "roles/artifactregistry.reader"
  member     = "serviceAccount:${google_service_account.nodes.email}"
}
resource "google_container_cluster" "test" {
  name                     = "vr-test-gke"
  location                 = "asia-northeast3-a"
  min_master_version       = var.cluster_version
  network                  = google_compute_network.test.id
  subnetwork               = google_compute_subnetwork.test.id
  remove_default_node_pool = true
  initial_node_count       = 1
  deletion_protection      = true
  networking_mode          = "VPC_NATIVE"
  datapath_provider        = "ADVANCED_DATAPATH"
  enable_shielded_nodes    = true
  dynamic "control_plane_endpoints_config" {
    for_each = var.github_cicd_enabled ? [true] : []
    content {
      dns_endpoint_config { allow_external_traffic = true }
      ip_endpoints_config { enabled = true }
    }
  }
  release_channel { channel = "REGULAR" }
  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }
  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = var.operator_cidr
      display_name = "current-operator"
    }
  }
  master_auth {
    client_certificate_config { issue_client_certificate = false }
  }
  workload_identity_config { workload_pool = "igotticket-516502.svc.id.goog" }
  addons_config {
    http_load_balancing { disabled = true }
    horizontal_pod_autoscaling { disabled = true }
    gce_persistent_disk_csi_driver_config { enabled = true }
  }
  logging_config { enable_components = ["SYSTEM_COMPONENTS"] }
  monitoring_config { enable_components = ["SYSTEM_COMPONENTS"] }
  maintenance_policy {
    recurring_window {
      start_time = "2026-12-05T18:00:00Z"
      end_time   = "2026-12-06T06:00:00Z"
      recurrence = "FREQ=WEEKLY;BYDAY=SA,SU"
    }
  }
  depends_on = [google_project_iam_member.nodes, google_artifact_registry_repository_iam_member.images]
}
resource "google_container_node_pool" "test" {
  name           = "test-pool"
  location       = "asia-northeast3-a"
  cluster        = google_container_cluster.test.name
  node_count     = 1
  node_locations = ["asia-northeast3-a"]
  management {
    auto_repair  = true
    auto_upgrade = true
  }
  upgrade_settings {
    max_surge       = 0
    max_unavailable = 1
  }
  node_config {
    machine_type    = "e2-standard-2"
    disk_type       = "pd-balanced"
    disk_size_gb    = 30
    image_type      = "COS_CONTAINERD"
    service_account = google_service_account.nodes.email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    metadata        = { disable-legacy-endpoints = "true" }
    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
    workload_metadata_config { mode = "GKE_METADATA" }
  }
  lifecycle { ignore_changes = [node_count] }
}
resource "google_dns_managed_zone" "private" {
  name       = "vr-test-gke-private"
  dns_name   = "test.vr.internal."
  visibility = "private"
  private_visibility_config {
    networks { network_url = google_compute_network.test.id }
  }
}
resource "google_dns_record_set" "services" {
  for_each     = { core = "10.42.0.20", game = "10.42.0.21", data = "10.42.0.22" }
  name         = "${each.key}.test.vr.internal."
  type         = "A"
  ttl          = 30
  managed_zone = google_dns_managed_zone.private.name
  rrdatas      = [each.value]
}
resource "google_service_account" "scheduler" {
  account_id   = "vr-test-gke-hours"
  display_name = "Weekday GKE test node pool schedule"
}
resource "google_project_iam_custom_role" "resize" {
  project     = "igotticket-516502"
  role_id     = "vrTestGkeResize"
  title       = "Resize the test GKE node pool"
  permissions = ["container.clusters.update"]
}
resource "google_project_iam_member" "resize" {
  project = "igotticket-516502"
  role    = google_project_iam_custom_role.resize.name
  member  = "serviceAccount:${google_service_account.scheduler.email}"
  condition {
    title      = "OnlyVrTestGke"
    expression = "resource.name.endsWith('/asia-northeast3-a/clusters/vr-test-gke') || resource.name.endsWith('/asia-northeast3-a/clusters/vr-test-gke/nodePools/test-pool')"
  }
}
locals {
  resize_uri = "https://container.googleapis.com/v1/projects/igotticket-516502/locations/asia-northeast3-a/clusters/vr-test-gke/nodePools/test-pool:setSize"
}
resource "google_cloud_scheduler_job" "start" {
  name      = "vr-test-gke-start"
  region    = "asia-northeast3"
  schedule  = "0 9 * * MON-FRI"
  time_zone = "Asia/Seoul"
  paused    = !var.schedule_enabled
  http_target {
    uri         = local.resize_uri
    http_method = "POST"
    headers     = { "Content-Type" = "application/json" }
    body        = base64encode(jsonencode({ nodeCount = 1 }))
    oauth_token {
      service_account_email = google_service_account.scheduler.email
      scope                 = "https://www.googleapis.com/auth/cloud-platform"
    }
  }
  depends_on = [google_project_iam_member.resize, google_container_node_pool.test]
}
resource "google_cloud_scheduler_job" "stop" {
  name      = "vr-test-gke-stop"
  region    = "asia-northeast3"
  schedule  = "0 18 * * MON-FRI"
  time_zone = "Asia/Seoul"
  paused    = !var.schedule_enabled
  http_target {
    uri         = local.resize_uri
    http_method = "POST"
    headers     = { "Content-Type" = "application/json" }
    body        = base64encode(jsonencode({ nodeCount = 0 }))
    oauth_token {
      service_account_email = google_service_account.scheduler.email
      scope                 = "https://www.googleapis.com/auth/cloud-platform"
    }
  }
  depends_on = [google_project_iam_member.resize, google_container_node_pool.test]
}
output "edge_ip" { value = google_compute_address.edge.address }
output "cluster_name" { value = google_container_cluster.test.name }
