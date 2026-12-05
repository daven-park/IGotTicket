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

variable "compact_test" {
  type    = bool
  default = false
  validation {
    condition     = !var.compact_test || var.environment == "test"
    error_message = "The compact host is restricted to the test environment."
  }
}

variable "test_schedule" {
  type = object({
    start_hour    = number
    stop_hour     = number
    weekdays_only = bool
  })
  default = null
  validation {
    condition = var.test_schedule == null ? true : (
      var.compact_test && var.environment == "test" &&
      var.test_schedule.start_hour >= 0 && var.test_schedule.start_hour <= 23 &&
      var.test_schedule.stop_hour >= 0 && var.test_schedule.stop_hour <= 23 &&
      floor(var.test_schedule.start_hour) == var.test_schedule.start_hour &&
      floor(var.test_schedule.stop_hour) == var.test_schedule.stop_hour &&
      var.test_schedule.stop_hour > var.test_schedule.start_hour
    )
    error_message = "Scheduling requires compact test with integer hours 0-23 and a later stop hour."
  }
}

locals {
  prefix = "vr-${var.environment}"
  hosts  = var.compact_test ? { app = 10 } : { core = 10, catalog = 11, game = 12 }
}

resource "google_compute_address" "test" {
  count = var.compact_test ? 1 : 0
  name  = "${local.prefix}-ip"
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

resource "google_compute_resource_policy" "test_hours" {
  count  = var.test_schedule == null ? 0 : 1
  name   = "${local.prefix}-hours"
  region = google_compute_subnetwork.app.region
  instance_schedule_policy {
    time_zone = "Asia/Seoul"
    vm_start_schedule {
      schedule = "0 ${var.test_schedule.start_hour} * * ${var.test_schedule.weekdays_only ? "MON-FRI" : "*"}"
    }
    vm_stop_schedule {
      schedule = "0 ${var.test_schedule.stop_hour} * * ${var.test_schedule.weekdays_only ? "MON-FRI" : "*"}"
    }
  }
}

resource "google_compute_instance" "app" {
  for_each            = local.hosts
  name                = "${local.prefix}-${each.key}"
  machine_type        = contains(["core", "app"], each.key) ? "e2-standard-2" : "e2-medium"
  deletion_protection = true
  resource_policies   = var.test_schedule == null ? [] : [google_compute_resource_policy.test_hours[0].self_link]
  labels              = { environment = var.environment, role = each.key }
  tags                = ["${local.prefix}-${each.key}"]
  metadata            = { enable-oslogin = "TRUE", block-project-ssh-keys = "TRUE" }

  boot_disk {
    initialize_params {
      image = var.ubuntu_image
      size  = var.compact_test ? 50 : 30
      type  = "pd-balanced"
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.app.id
    network_ip = cidrhost(var.subnet, each.value)
    dynamic "access_config" {
      for_each = var.compact_test ? [true] : []
      content {
        nat_ip = google_compute_address.test[0].address
      }
    }
  }

  service_account {
    email  = "${local.prefix}-${each.key}@igotticket-516502.iam.gserviceaccount.com"
    scopes = ["cloud-platform"]
  }
}

resource "google_compute_firewall" "peer" {
  for_each    = var.compact_test ? {} : { core = ["game"], game = ["core"], catalog = ["core"] }
  name        = "${local.prefix}-to-${each.key}"
  network     = google_compute_network.app.id
  source_tags = [for role in each.value : "${local.prefix}-${role}"]
  target_tags = ["${local.prefix}-${each.key}"]
  allow {
    protocol = "tcp"
    ports    = ["8080"]
  }
}

resource "google_compute_firewall" "test_https" {
  count         = var.compact_test ? 1 : 0
  name          = "${local.prefix}-https"
  network       = google_compute_network.app.id
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["${local.prefix}-app"]
  allow {
    protocol = "tcp"
    ports    = ["443"]
  }
}

resource "google_compute_firewall" "test_iap" {
  count         = var.compact_test ? 1 : 0
  name          = "${local.prefix}-iap"
  network       = google_compute_network.app.id
  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["${local.prefix}-app"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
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
