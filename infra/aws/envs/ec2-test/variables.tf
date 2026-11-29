variable "expected_account_id" {
  type = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_account_id))
    error_message = "Supply the reviewed AWS account ID."
  }
}

variable "availability_zone" {
  type = string
  validation {
    condition     = can(regex("^ap-northeast-2[a-d]$", var.availability_zone))
    error_message = "Supply a reviewed Seoul availability zone."
  }
}

variable "ami_id" {
  type        = string
  description = "Reviewed Linux x86_64 AMI with cloud-init, AWS CLI v2, SSM Agent, Docker Engine/Compose v2, and no enabled SSH listener."
  validation {
    condition     = can(regex("^ami-[0-9a-f]{17}$", var.ami_id))
    error_message = "Supply the reviewed regional AMI ID."
  }
}

variable "instance_type" {
  type    = string
  default = "t3.medium"
  validation {
    condition     = contains(["t3.medium", "t3.large"], var.instance_type)
    error_message = "Use the reviewed x86 instance size."
  }
}

variable "data_gib" {
  type    = number
  default = 30
  validation {
    condition     = var.data_gib >= 30 && var.data_gib <= 100 && floor(var.data_gib) == var.data_gib
    error_message = "Review a data disk size between 30 and 100 GiB."
  }
}

variable "test_hostname" {
  type = string
  validation {
    condition = (
      length(var.test_hostname) <= 253 &&
      can(regex("^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z]{2,63}$", var.test_hostname)) &&
      var.test_hostname != "igott.duckdns.org"
    )
    error_message = "Provide a dedicated test DNS name."
  }
}

variable "client_ipv4_cidrs" {
  type = set(string)
  validation {
    condition = (
      length(var.client_ipv4_cidrs) > 0 && length(var.client_ipv4_cidrs) <= 10 &&
      alltrue([for cidr in var.client_ipv4_cidrs : can(cidrnetmask(cidr)) && endswith(cidr, "/32") && cidr != "0.0.0.0/32"])
    )
    error_message = "Review one to ten fixed IPv4 /32 client/runner addresses."
  }
}

variable "repository_prefix" {
  type        = string
  description = "Approved existing baseline repository prefix or new test-only prefix. Repository creation is separate."
  validation {
    condition     = contains(["ticketing-aws-baseline", "virtual-room-ec2-test"], var.repository_prefix)
    error_message = "Select a separately reviewed pair of test image repositories."
  }
}

variable "postgres_image" {
  type = string
  validation {
    condition     = can(regex("^postgres@sha256:[a-f0-9]{64}$", var.postgres_image))
    error_message = "Pin an official PostgreSQL 16 image digest."
  }
}

variable "redis_image" {
  type = string
  validation {
    condition     = can(regex("^redis@sha256:[a-f0-9]{64}$", var.redis_image))
    error_message = "Pin an official Redis 7 image digest."
  }
}

variable "caddy_image" {
  type = string
  validation {
    condition     = can(regex("^caddy@sha256:[a-f0-9]{64}$", var.caddy_image))
    error_message = "Pin an official Caddy 2 image digest."
  }
}
