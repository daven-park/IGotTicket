output "instance_name" {
  description = "Created VM instance name."
  value       = google_compute_instance.app.name
}

output "external_ip" {
  description = "Static external IP attached to the VM."
  value       = google_compute_address.app.address
}

output "frontend_url" {
  description = "Frontend URL served by the baseline VM."
  value       = "http://${google_compute_address.app.address}:5173"
}

output "backend_url" {
  description = "Backend API URL served by the baseline VM."
  value       = "http://${google_compute_address.app.address}:8080"
}

output "ssh_command" {
  description = "SSH command using gcloud."
  value       = "gcloud compute ssh ${google_compute_instance.app.name} --zone ${var.zone} --project ${var.project_id}"
}

