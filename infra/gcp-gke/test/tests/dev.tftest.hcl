mock_provider "google" {}

variables {
  operator_cidr   = "192.0.2.1/32"
  cluster_version = "1.36.4-gke.2377003"
}

run "DEV_01_disabled" {
  command = plan
  assert {
    condition     = length(google_container_node_pool.dev) == 0 && length(google_compute_address.dev) == 0 && length(google_cloud_tasks_queue.dev_stop) == 0 && length(google_service_account.dev_stop) == 0
    error_message = "A normal plan must not introduce a dev pool."
  }
}

run "DEV_01_dormant" {
  command = plan
  variables {
    dev_pool_enabled = true
  }
  assert {
    condition = (
      google_container_node_pool.dev[0].name == "dev-pool" &&
      google_container_node_pool.dev[0].node_count == 0 &&
      length(google_container_node_pool.dev[0].autoscaling) == 0 &&
      google_container_node_pool.dev[0].node_config[0].taint[0].key == "igotticket.dev/session" &&
      google_container_node_pool.dev[0].node_config[0].taint[0].value == "dev" &&
      google_container_node_pool.dev[0].node_config[0].taint[0].effect == "NO_SCHEDULE" &&
      google_container_node_pool.test.name == "test-pool" &&
      endswith(google_cloud_scheduler_job.start.http_target[0].uri, "/nodePools/test-pool:setSize") &&
      endswith(google_cloud_scheduler_job.stop.http_target[0].uri, "/nodePools/test-pool:setSize")
    )
    error_message = "Dev must start at zero with no autoscaling and remain outside the weekday schedules."
  }
}

run "DEV_02_address" {
  command = plan
  variables {
    dev_pool_enabled = true
  }
  assert {
    condition     = google_compute_address.dev[0].name == "vr-dev-edge" && google_compute_address.dev[0].region == "asia-northeast3"
    error_message = "Separate regional IP required."
  }
}

run "DEV_04_stop_queue" {
  command = plan
  variables {
    dev_pool_enabled = true
  }
  assert {
    condition = (
      google_cloud_tasks_queue.dev_stop[0].location == "asia-northeast3" &&
      google_cloud_tasks_queue.dev_stop[0].name == "vr-dev-stop" &&
      google_service_account.dev_stop[0].account_id == "vr-dev-stop"
    )
    error_message = "Use a dedicated queue and identity for emergency shutdown."
  }
}
