mock_provider "google" {}

variables {
  environment   = "test"
  subnet        = "10.20.0.0/24"
  compact_test  = true
  ubuntu_image  = "projects/ubuntu-os-cloud/global/images/ubuntu-2404-noble-amd64-v20000101"
  test_schedule = {
    start_hour    = 9
    stop_hour     = 18
    weekdays_only = true
  }
}

run "scheduled_test" {
  command = plan
  assert {
    condition = (
      length(google_compute_resource_policy.test_hours) == 1 &&
      google_compute_resource_policy.test_hours[0].instance_schedule_policy[0].time_zone == "Asia/Seoul" &&
      google_compute_resource_policy.test_hours[0].instance_schedule_policy[0].vm_start_schedule[0].schedule == "0 9 * * MON-FRI" &&
      google_compute_resource_policy.test_hours[0].instance_schedule_policy[0].vm_stop_schedule[0].schedule == "0 18 * * MON-FRI" &&
      google_compute_resource_policy.test_hours[0].region == google_compute_subnetwork.app.region &&
      google_compute_instance.app["app"].resource_policies == tolist([google_compute_resource_policy.test_hours[0].self_link])
    )
    error_message = "TIME-01 requires the Korean weekday schedule attached to the test VM in the same region."
  }
}

run "disabled" {
  command = plan
  variables {
    test_schedule = null
  }
  assert {
    condition     = length(google_compute_resource_policy.test_hours) == 0 && length(google_compute_instance.app["app"].resource_policies) == 0
    error_message = "TIME-02 requires a removable schedule."
  }
}

run "daily_override" {
  command = plan
  variables {
    test_schedule = { start_hour = 10, stop_hour = 20, weekdays_only = false }
  }
  assert {
    condition = (
      google_compute_resource_policy.test_hours[0].instance_schedule_policy[0].vm_start_schedule[0].schedule == "0 10 * * *" &&
      google_compute_resource_policy.test_hours[0].instance_schedule_policy[0].vm_stop_schedule[0].schedule == "0 20 * * *"
    )
    error_message = "TIME-01 requires daily and hour overrides to reach the policy."
  }
}

run "reject_production" {
  command = plan
  variables {
    environment  = "production"
    compact_test = false
  }
  expect_failures = [var.test_schedule]
}

run "reject_hours" {
  command = plan
  variables {
    test_schedule = { start_hour = 24, stop_hour = 18, weekdays_only = true }
  }
  expect_failures = [var.test_schedule]
}

run "reject_fraction" {
  command = plan
  variables {
    test_schedule = { start_hour = 9.5, stop_hour = 18, weekdays_only = true }
  }
  expect_failures = [var.test_schedule]
}

run "reject_reversed" {
  command = plan
  variables {
    test_schedule = { start_hour = 18, stop_hour = 9, weekdays_only = true }
  }
  expect_failures = [var.test_schedule]
}
