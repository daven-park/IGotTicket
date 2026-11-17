mock_provider "google" {}

variables {
  project_id          = "virtual-room-test"
  zone                = "asia-northeast3-a"
  name                = "virtual-room-dev"
  network_id          = "projects/virtual-room-test/global/networks/dev"
  subnetwork_id       = "projects/virtual-room-test/regions/asia-northeast3/subnetworks/dev"
  admin_cidrs         = ["203.0.113.10/32"]
  machine_type        = "e2-standard-2"
  deletion_protection = true
}

run "single_zone_private_nodes" {
  command = plan
  assert {
    condition     = google_container_node_pool.this.node_count == 1 && length(google_container_node_pool.this.node_locations) == 1
    error_message = "Dev must start with one node in one zone."
  }
  assert {
    condition     = google_container_cluster.this.location == var.zone
    error_message = "The control plane must use the requested zone."
  }
  assert {
    condition     = google_container_cluster.this.private_cluster_config[0].enable_private_nodes && google_container_cluster.this.deletion_protection
    error_message = "Private nodes and deletion protection must be enabled."
  }
  assert {
    condition     = google_container_cluster.this.workload_identity_config[0].workload_pool == "virtual-room-test.svc.id.goog"
    error_message = "Workload Identity must use the target project."
  }
}
