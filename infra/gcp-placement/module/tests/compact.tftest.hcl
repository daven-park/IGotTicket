mock_provider "google" {}

variables {
  environment  = "test"
  subnet       = "10.20.0.0/24"
  compact_test = true
  ubuntu_image = "projects/ubuntu-os-cloud/global/images/ubuntu-2404-noble-amd64-v20000101"
}

run "compact_test_host" {
  command = plan

  assert {
    condition = length(google_compute_instance.app) == 1 && (
      google_compute_instance.app["app"].name == "vr-test-app" &&
      google_compute_instance.app["app"].machine_type == "e2-standard-2" &&
      google_compute_instance.app["app"].boot_disk[0].initialize_params[0].size == 50 &&
      google_compute_instance.app["app"].service_account[0].email == "vr-test-app@igotticket-516502.iam.gserviceaccount.com" &&
      length(google_compute_instance.app["app"].network_interface[0].access_config) == 1
    )
    error_message = "COST-01/02 require a single test host with a public address and 50 GiB disk."
  }

  assert {
    condition = (
      length(google_compute_address.test) == 1 && length(google_compute_firewall.peer) == 0 &&
      one(google_compute_firewall.test_https[0].allow).ports == tolist(["443"]) &&
      google_compute_firewall.test_https[0].source_ranges == toset(["0.0.0.0/0"]) &&
      one(google_compute_firewall.test_iap[0].allow).ports == tolist(["22"]) &&
      google_compute_firewall.test_iap[0].source_ranges == toset(["35.235.240.0/20"])
    )
    error_message = "COST-02 allows HTTPS and IAP management, with no peer or data ports."
  }
}

run "reject_production_compact" {
  command = plan
  variables {
    environment = "production"
  }
  expect_failures = [var.compact_test]
}
