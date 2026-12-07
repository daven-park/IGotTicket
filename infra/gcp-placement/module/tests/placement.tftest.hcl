mock_provider "google" {}

variables {
  environment  = "production"
  subnet       = "10.30.0.0/24"
  ubuntu_image = "projects/ubuntu-os-cloud/global/images/ubuntu-2404-noble-amd64-v20000101"
}

run "private_service_targets" {
  command = plan

  assert {
    condition = alltrue([
      for role, vm in google_compute_instance.app :
      vm.name == "vr-production-${role}" &&
      vm.service_account[0].email == "vr-production-${role}@igotticket-516502.iam.gserviceaccount.com" &&
      length(vm.network_interface[0].access_config) == 0 &&
      !contains(keys(vm.metadata), "startup-script")
    ]) && length(google_compute_instance.app) == 3
    error_message = "Each private service VM must have its own runtime identity."
  }

  assert {
    condition     = google_compute_subnetwork.app.ip_cidr_range == "10.30.0.0/24" && google_dns_managed_zone.private.dns_name == "production.vr.internal."
    error_message = "Private network and DNS must match the selected environment."
  }

  assert {
    condition     = length(google_compute_address.test) == 0 && length(google_compute_firewall.peer) == 3 && alltrue([for vm in google_compute_instance.app : vm.boot_disk[0].initialize_params[0].size == 30])
    error_message = "Production must keep three private hosts and 30 GiB boot disks."
  }

  assert {
    condition     = length(google_compute_resource_policy.test_hours) == 0 && alltrue([for vm in google_compute_instance.app : length(vm.resource_policies) == 0])
    error_message = "TIME-02 keeps production without a scheduled shutdown."
  }
}
