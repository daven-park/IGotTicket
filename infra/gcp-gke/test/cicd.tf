variable "github_cicd_enabled" {
  type        = bool
  default     = false
  description = "Reviewed develop publisher and default-branch deploy controller; no main application deployment."
}

locals {
  github_repository_id = "1244380804"
  github_owner_id      = "80505099"
  github_workflow_root = "daven-park/virtual_room_test/.github/workflows"
}

resource "google_service_account" "cicd_publisher" {
  count        = var.github_cicd_enabled ? 1 : 0
  account_id   = "vr-gke-ci-publisher"
  display_name = "Develop app images only, no cluster or secret access"
}
resource "google_service_account" "cicd_deployer" {
  count        = var.github_cicd_enabled ? 1 : 0
  account_id   = "vr-gke-ci-deployer"
  display_name = "Test GKE image rollout only, namespace RBAC separately managed"
}
resource "google_artifact_registry_repository_iam_member" "cicd_publisher" {
  count      = var.github_cicd_enabled ? 1 : 0
  location   = "asia-northeast3"
  repository = "vr-test"
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.cicd_publisher[0].email}"
}
resource "google_artifact_registry_repository_iam_member" "cicd_reader" {
  count      = var.github_cicd_enabled ? 1 : 0
  location   = "asia-northeast3"
  repository = "vr-test"
  role       = "roles/artifactregistry.reader"
  member     = "serviceAccount:${google_service_account.cicd_deployer[0].email}"
}
resource "google_project_iam_custom_role" "cicd_connect" {
  count       = var.github_cicd_enabled ? 1 : 0
  project     = "igotticket-516502"
  role_id     = "vrGkeCicdConnect"
  title       = "Connect to the test GKE control plane"
  permissions = ["container.clusters.get", "container.clusters.connect"]
}
resource "google_project_iam_member" "cicd_connect" {
  count   = var.github_cicd_enabled ? 1 : 0
  project = "igotticket-516502"
  role    = google_project_iam_custom_role.cicd_connect[0].name
  member  = "serviceAccount:${google_service_account.cicd_deployer[0].email}"
  condition {
    title      = "OnlyVrTestGkeControlPlane"
    expression = "resource.name.endsWith('/asia-northeast3-a/clusters/vr-test-gke')"
  }
}
resource "google_iam_workload_identity_pool" "cicd" {
  count                     = var.github_cicd_enabled ? 1 : 0
  workload_identity_pool_id = "vr-gke-cicd"
  display_name              = "Reviewed develop GKE release"
}
resource "google_iam_workload_identity_pool_provider" "publisher" {
  count                              = var.github_cicd_enabled ? 1 : 0
  workload_identity_pool_id          = google_iam_workload_identity_pool.cicd[0].workload_identity_pool_id
  workload_identity_pool_provider_id = "publisher"
  attribute_mapping = {
    "google.subject"          = "assertion.sub"
    "attribute.pipeline"      = "'publisher'"
    "attribute.repository_id" = "assertion.repository_id"
  }
  attribute_condition = "assertion.repository_id == '${local.github_repository_id}' && assertion.repository_owner_id == '${local.github_owner_id}' && assertion.ref == 'refs/heads/develop' && assertion.event_name == 'push' && assertion.workflow_ref == '${local.github_workflow_root}/gke-develop.yml@refs/heads/develop' && assertion.environment == 'gke-test-images'"
  oidc { issuer_uri = "https://token.actions.githubusercontent.com" }
}
resource "google_iam_workload_identity_pool_provider" "deployer" {
  count                              = var.github_cicd_enabled ? 1 : 0
  workload_identity_pool_id          = google_iam_workload_identity_pool.cicd[0].workload_identity_pool_id
  workload_identity_pool_provider_id = "deployer"
  attribute_mapping = {
    "google.subject"          = "assertion.sub"
    "attribute.pipeline"      = "'deployer'"
    "attribute.repository_id" = "assertion.repository_id"
  }
  attribute_condition = "assertion.repository_id == '${local.github_repository_id}' && assertion.repository_owner_id == '${local.github_owner_id}' && assertion.ref == 'refs/heads/main' && assertion.event_name in ['workflow_run', 'schedule', 'workflow_dispatch'] && assertion.workflow_ref == '${local.github_workflow_root}/gke-deploy.yml@refs/heads/main' && assertion.environment == 'gke-test-deploy'"
  oidc { issuer_uri = "https://token.actions.githubusercontent.com" }
}
resource "google_service_account_iam_member" "cicd_publish_identity" {
  count              = var.github_cicd_enabled ? 1 : 0
  service_account_id = google_service_account.cicd_publisher[0].name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.cicd[0].name}/attribute.pipeline/publisher"
}
resource "google_service_account_iam_member" "cicd_deploy_identity" {
  count              = var.github_cicd_enabled ? 1 : 0
  service_account_id = google_service_account.cicd_deployer[0].name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.cicd[0].name}/attribute.pipeline/deployer"
}
