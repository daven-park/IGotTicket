resource "random_password" "jwt_secret" {
  length  = 64
  special = false
}

resource "google_compute_network" "this" {
  name                    = "${var.name_prefix}-vpc"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "this" {
  name          = "${var.name_prefix}-subnet"
  ip_cidr_range = "10.10.0.0/24"
  network       = google_compute_network.this.id
  region        = var.region
}

resource "google_compute_address" "app" {
  name   = "${var.name_prefix}-ip"
  region = var.region
}

resource "google_compute_firewall" "ssh" {
  name    = "${var.name_prefix}-allow-ssh"
  network = google_compute_network.this.name

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  source_ranges = var.ssh_source_ranges
  target_tags   = ["${var.name_prefix}-ssh"]
}

resource "google_compute_firewall" "app" {
  name    = "${var.name_prefix}-allow-app"
  network = google_compute_network.this.name

  allow {
    protocol = "tcp"
    ports    = ["5173", "8080"]
  }

  source_ranges = var.app_source_ranges
  target_tags   = ["${var.name_prefix}-app"]
}

resource "google_compute_instance" "app" {
  name         = "${var.name_prefix}-app"
  machine_type = var.machine_type
  zone         = var.zone
  tags         = ["${var.name_prefix}-ssh", "${var.name_prefix}-app"]
  labels       = var.labels

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
      size  = var.boot_disk_size_gb
      type  = "pd-balanced"
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.this.id

    access_config {
      nat_ip = google_compute_address.app.address
    }
  }

  metadata = {
    startup-script = templatefile("${path.module}/scripts/startup.sh.tftpl", {
      app_repo_url         = var.app_repo_url
      app_repo_ref         = var.app_repo_ref
      external_ip          = google_compute_address.app.address
      db_name              = var.db_name
      db_username          = var.db_username
      db_password          = var.db_password
      redis_password       = var.redis_password
      jwt_secret           = random_password.jwt_secret.result
      cors_allowed_origins = "http://${google_compute_address.app.address}:5173"
      vite_api_base_url    = "http://${google_compute_address.app.address}:8080"
    })
  }

  service_account {
    scopes = ["cloud-platform"]
  }
}

resource "google_project_service" "iap" {
  project = var.project_id
  service = "iap.googleapis.com"

  disable_on_destroy = false
}

resource "google_compute_firewall" "iap_ssh" {
  name    = "${var.name_prefix}-allow-iap-ssh"
  network = google_compute_network.this.name

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["${var.name_prefix}-ssh"]
}

resource "google_project_iam_member" "github_actions_iap_tunnel" {
  count = var.github_actions_service_account_email == "" ? 0 : 1

  project = var.project_id
  role    = "roles/iap.tunnelResourceAccessor"
  member  = "serviceAccount:${var.github_actions_service_account_email}"

  depends_on = [google_project_service.iap]
}
