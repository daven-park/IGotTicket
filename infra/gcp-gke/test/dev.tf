variable "dev_pool_enabled" {
  type        = bool
  default     = false
  description = "Provision the dormant dev pool only after isolating scheduled workloads."
}

resource "google_container_node_pool" "dev" {
  count          = var.dev_pool_enabled ? 1 : 0
  name           = "dev-pool"
  location       = "asia-northeast3-a"
  cluster        = google_container_cluster.test.name
  node_count     = 0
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
    taint {
      key    = "igotticket.dev/session"
      value  = "dev"
      effect = "NO_SCHEDULE"
    }
    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
    workload_metadata_config { mode = "GKE_METADATA" }
  }
  lifecycle {
    ignore_changes  = [node_count]
    prevent_destroy = true
  }
}

resource "google_compute_address" "dev" {
  count        = var.dev_pool_enabled ? 1 : 0
  name         = "vr-dev-edge"
  region       = "asia-northeast3"
  address_type = "EXTERNAL"
  network_tier = "PREMIUM"
  lifecycle { prevent_destroy = true }
}

# No IAM bindings are granted by this module. Test the stop identity before activation.
resource "google_service_account" "dev_stop" {
  count        = var.dev_pool_enabled ? 1 : 0
  account_id   = "vr-dev-stop"
  display_name = "Emergency dev node pool shutdown"
}

resource "google_cloud_tasks_queue" "dev_stop" {
  count    = var.dev_pool_enabled ? 1 : 0
  name     = "vr-dev-stop"
  location = "asia-northeast3"
  rate_limits {
    max_concurrent_dispatches = 1
    max_dispatches_per_second = 1
  }
  retry_config {
    max_attempts       = 12
    min_backoff        = "10s"
    max_backoff        = "60s"
    max_doublings      = 3
    max_retry_duration = "600s"
  }
}
