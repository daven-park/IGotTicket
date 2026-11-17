# Cloud Monitoring dashboard is platform infrastructure, so Terraform—not an
# imperative console edit—owns the query filters and widget layout.
resource "google_monitoring_dashboard" "gke_load_test" {
  project        = var.project_id
  dashboard_json = file("${path.module}/monitoring-dashboard.json")
}
