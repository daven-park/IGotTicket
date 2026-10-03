mock_provider "google" {}

variables {
  project_id  = "virtual-room-test"
  admin_cidrs = ["203.0.113.10/32"]
}

run "foundation_plan" {
  command = plan

  assert {
    condition     = module.gke.cluster_name == "virtual-room-dev"
    error_message = "The dev cluster name must be stable."
  }
}

run "reject_public_api_access" {
  command = plan
  variables {
    admin_cidrs = ["0.0.0.0/0"]
  }
  expect_failures = [var.admin_cidrs]
}

run "reject_empty_access_list" {
  command = plan
  variables {
    admin_cidrs = []
  }
  expect_failures = [var.admin_cidrs]
}
