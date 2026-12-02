mock_provider "google" {}

variables {
  environment  = "test"
  subnet       = "10.20.0.0/24"
  ubuntu_image = "projects/ubuntu-os-cloud/global/images/ubuntu-2404-noble-amd64-v20000101"
}

run "private_service_targets" {
  command = plan

  assert {
    condition = alltrue([
      for role, vm in google_compute_instance.app :
      vm.name == "vr-test-${role}" &&
      vm.service_account[0].email == "vr-test-${role}@igotticket-516502.iam.gserviceaccount.com" &&
      length(vm.network_interface[0].access_config) == 0 &&
      !contains(keys(vm.metadata), "startup-script")
    ]) && length(google_compute_instance.app) == 3
    error_message = "Each private service VM must have its own runtime identity."
  }

  assert {
    condition     = google_compute_subnetwork.app.ip_cidr_range == "10.20.0.0/24" && google_dns_managed_zone.private.dns_name == "test.vr.internal."
    error_message = "Private network and DNS must match the selected environment."
  }
}
