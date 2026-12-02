terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "= 6.50.0"
    }
  }
}

variable "environment" { type = string }
variable "subnet" { type = string }
variable "ubuntu_image" { type = string }

locals {
  prefix = "vr-${var.environment}"
  hosts  = { core = 10, catalog = 11, game = 12 }
}

resource "google_compute_network" "app" {
  name                    = local.prefix
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "app" {
  name                     = local.prefix
  network                  = google_compute_network.app.id
  ip_cidr_range            = var.subnet
  private_ip_google_access = true
}

resource "google_compute_instance" "app" {
  for_each            = local.hosts
  name                = "${local.prefix}-${each.key}"
  machine_type        = each.key == "core" ? "e2-standard-2" : "e2-medium"
  deletion_protection = true
  labels              = { environment = var.environment, role = each.key }
  tags                = ["${local.prefix}-${each.key}"]
  metadata            = { enable-oslogin = "TRUE", block-project-ssh-keys = "TRUE" }

  boot_disk {
    initialize_params {
      image = var.ubuntu_image
      size  = 30
      type  = "pd-balanced"
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.app.id
    network_ip = cidrhost(var.subnet, each.value)
  }

  service_account {
    email  = "${local.prefix}-${each.key}@igotticket-516502.iam.gserviceaccount.com"
    scopes = ["cloud-platform"]
  }
}

resource "google_compute_firewall" "peer" {
  for_each    = { core = ["game"], game = ["core"], catalog = ["core"] }
  name        = "${local.prefix}-to-${each.key}"
  network     = google_compute_network.app.id
  source_tags = [for role in each.value : "${local.prefix}-${role}"]
  target_tags = ["${local.prefix}-${each.key}"]
  allow {
    protocol = "tcp"
    ports    = ["8080"]
  }
}

resource "google_dns_managed_zone" "private" {
  name       = "${local.prefix}-private"
  dns_name   = "${var.environment}.vr.internal."
  visibility = "private"
  private_visibility_config {
    networks {
      network_url = google_compute_network.app.self_link
    }
  }
}

resource "google_dns_record_set" "app" {
  for_each     = local.hosts
  name         = "${each.key}.${google_dns_managed_zone.private.dns_name}"
  managed_zone = google_dns_managed_zone.private.name
  type         = "A"
  ttl          = 60
  rrdatas      = [google_compute_instance.app[each.key].network_interface[0].network_ip]
}
