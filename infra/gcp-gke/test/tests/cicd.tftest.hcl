mock_provider "google" {}
variables {
  operator_cidr       = "192.0.2.1/32"
  cluster_version     = "1.36.4-gke.2377003"
  github_cicd_enabled = true
}
run "CD_02_scoped_keyless_identities" {
  command = plan
  assert {
    condition     = toset(google_project_iam_custom_role.cicd_connect[0].permissions) == toset(["container.clusters.get", "container.clusters.connect"])
    error_message = "The deployer cannot resize clusters or read application secrets."
  }
  assert {
    condition     = google_artifact_registry_repository_iam_member.cicd_publisher[0].role == "roles/artifactregistry.writer" && google_artifact_registry_repository_iam_member.cicd_publisher[0].repository == "vr-test"
    error_message = "Publisher is restricted to the test repository."
  }
  assert {
    condition     = strcontains(google_iam_workload_identity_pool_provider.publisher[0].attribute_condition, "refs/heads/develop") && strcontains(google_iam_workload_identity_pool_provider.publisher[0].attribute_condition, "1244380804")
    error_message = "Publisher must check numeric repository identity and develop ref."
  }
  assert {
    condition     = strcontains(google_iam_workload_identity_pool_provider.deployer[0].attribute_condition, ".github/workflows/gke-deploy.yml@refs/heads/main")
    error_message = "Only the reviewed default-branch controller can deploy develop images."
  }
}
run "CD_08_dns_identity_endpoint_preserves_operator_ip_guard" {
  command = plan
  assert {
    condition     = google_container_cluster.test.control_plane_endpoints_config[0].dns_endpoint_config[0].allow_external_traffic && one(google_container_cluster.test.master_authorized_networks_config[0].cidr_blocks).cidr_block == "192.0.2.1/32"
    error_message = "Enable IAM DNS endpoint without opening IP access to the Internet."
  }
}
