terraform {
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}
variable "project_id" { type = string }
variable "zone" { type = string }
variable "name" { type = string }
variable "network_id" { type = string }
variable "subnetwork_id" { type = string }
variable "admin_cidrs" { type = set(string) }
variable "machine_type" { type = string }
variable "deletion_protection" { type = bool }

resource "google_service_account" "nodes" {
  project      = var.project_id
  account_id   = "${var.name}-nodes"
  display_name = "GKE dev nodes"
}
resource "google_project_iam_member" "nodes" {
  project = var.project_id
  role    = "roles/container.defaultNodeServiceAccount"
  member  = "serviceAccount:${google_service_account.nodes.email}"
}

# Private Artifact Registry images are pulled by nodes before a workload starts.
resource "google_project_iam_member" "nodes_artifact_reader" {
  project = var.project_id
  role    = "roles/artifactregistry.reader"
  member  = "serviceAccount:${google_service_account.nodes.email}"
}
resource "google_container_cluster" "this" {
  project  = var.project_id
  name     = var.name
  location = var.zone
  # Zonal clusters use location as the primary zone. Cluster-level
  # node_locations means additional zones and must not repeat location.
  network                  = var.network_id
  subnetwork               = var.subnetwork_id
  networking_mode          = "VPC_NATIVE"
  remove_default_node_pool = true
  initial_node_count       = 1
  deletion_protection      = var.deletion_protection
  enable_shielded_nodes    = true

  # Both the control-plane addon and node enforcement are required.
  # Enabling enforcement on an existing cluster recreates its nodes.
  addons_config {
    network_policy_config { disabled = false }
  }
  network_policy {
    enabled  = true
    provider = "CALICO"
  }

  # Also restrict the temporary default node pool created by GKE.
  node_config {
    service_account = google_service_account.nodes.email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    machine_type    = var.machine_type
    disk_size_gb    = 30
    disk_type       = "pd-balanced"
  }
  release_channel { channel = "REGULAR" }
  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }
  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.20.0.0/28"
  }
  master_authorized_networks_config {
    dynamic "cidr_blocks" {
      for_each = var.admin_cidrs
      content {
        cidr_block   = cidr_blocks.value
        display_name = "administrator"
      }
    }
  }
  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }
  logging_config { enable_components = ["SYSTEM_COMPONENTS", "WORKLOADS"] }
  monitoring_config {
    enable_components = ["SYSTEM_COMPONENTS"]
    managed_prometheus { enabled = true }
  }
  depends_on = [google_project_iam_member.nodes]
}
resource "google_container_node_pool" "this" {
  project        = var.project_id
  name           = "dev-pool"
  location       = var.zone
  cluster        = google_container_cluster.this.name
  node_locations = [var.zone]
  node_count     = 1
  management {
    auto_repair  = true
    auto_upgrade = true
  }
  upgrade_settings {
    max_surge       = 1
    max_unavailable = 0
  }
  node_config {
    machine_type    = var.machine_type
    disk_size_gb    = 30
    disk_type       = "pd-balanced"
    image_type      = "COS_CONTAINERD"
    service_account = google_service_account.nodes.email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    workload_metadata_config { mode = "GKE_METADATA" }
    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
    metadata = { disable-legacy-endpoints = "true" }
  }
}
output "cluster_name" { value = google_container_cluster.this.name }
output "node_service_account" { value = google_service_account.nodes.email }
