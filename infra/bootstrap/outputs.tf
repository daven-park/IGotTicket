output "state_bucket_name" {
  description = "Use this value in the GCS backend configuration for platform environments."
  value       = google_storage_bucket.terraform_state.name
}

output "enabled_services" {
  description = "APIs enabled by this bootstrap configuration."
  value       = sort(tolist(var.required_services))
}
