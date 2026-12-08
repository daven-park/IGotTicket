mock_provider "google" {}

variables {
  operator_cidr   = "192.0.2.1/32"
  cluster_version = "1.36.4-gke.2377003"
}

run "GKE_01_isolated_single_node" {
  command = plan
  assert {
    condition     = google_container_cluster.test.location == "asia-northeast3-a" && google_container_cluster.test.datapath_provider == "ADVANCED_DATAPATH"
    error_message = "Use zonal Dataplane V2."
  }
  assert {
    condition     = google_container_node_pool.test.node_count == 1 && google_container_node_pool.test.node_config[0].machine_type == "e2-standard-2" && length(google_container_node_pool.test.autoscaling) == 0
    error_message = "Single worker without automatic expansion."
  }
  assert {
    condition     = google_compute_subnetwork.test.ip_cidr_range == "10.40.0.0/24" && google_compute_network.test.name == "vr-test-gke"
    error_message = "Do not reuse GCE placement networking."
  }
}

run "GKE_06_paused_weekday_schedule" {
  command = plan
  assert {
    condition     = google_cloud_scheduler_job.start.schedule == "0 9 * * MON-FRI" && google_cloud_scheduler_job.stop.schedule == "0 18 * * MON-FRI" && google_cloud_scheduler_job.start.time_zone == "Asia/Seoul" && google_cloud_scheduler_job.start.paused && google_cloud_scheduler_job.stop.paused
    error_message = "Schedules must start paused until successful cutover."
  }
  assert {
    condition     = toset(google_project_iam_custom_role.resize.permissions) == toset(["container.clusters.update"])
    error_message = "Scheduler only resizes the selected cluster."
  }
}

run "GKE_01_reject_open_api" {
  command = plan
  variables { operator_cidr = "0.0.0.0/0" }
  expect_failures = [var.operator_cidr]
}
