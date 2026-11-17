variable "expected_account_id" {
  type      = string
  sensitive = true
  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_account_id))
    error_message = "Provide the reviewed target account ID privately."
  }
}
variable "admin_cidrs" {
  type = set(string)
  validation {
    condition = length(var.admin_cidrs) > 0 && alltrue([
      for cidr in var.admin_cidrs : can(cidrnetmask(cidr)) && endswith(cidr, "/32")
    ])
    error_message = "EKS public API access requires reviewed IPv4 /32 addresses."
  }
}
variable "operator_role_arn" {
  description = "Reviewed IAM role or user ARN for EKS access. Never use root."
  type        = string
  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:(role|user)/.+$", var.operator_role_arn))
    error_message = "Use an IAM role or user ARN, not a root principal."
  }
}
variable "availability_zones" {
  type = list(string)
  validation {
    condition     = length(var.availability_zones) == 2 && length(toset(var.availability_zones)) == 2 && alltrue([for az in var.availability_zones : can(regex("^ap-northeast-2[a-d]$", az))])
    error_message = "Choose two distinct supported Seoul AZs after checking availability."
  }
}
variable "kubernetes_version" {
  description = "Pin a currently standard-supported Seoul version after live lookup."
  type        = string
  validation {
    condition     = can(regex("^1\\.[0-9]{2}$", var.kubernetes_version))
    error_message = "Supply an explicit EKS minor version."
  }
}
variable "addon_versions" {
  description = "Pin versions compatible with the selected EKS minor; no most_recent drift."
  type = object({
    vpc_cni      = string, kube_proxy = string, coredns = string,
    pod_identity = string, ebs_csi = string
  })
}
variable "node_ami_release_version" {
  description = "Pin the reviewed AL2023 x86 EKS node release; never silently select latest."
  type        = string
  validation {
    condition     = can(regex("^1\\.[0-9]+\\.[0-9]+-[0-9]{8}$", var.node_ami_release_version))
    error_message = "Provide the reviewed EKS optimized AL2023 release version."
  }
}
variable "db_password" {
  type      = string
  sensitive = true
  ephemeral = true
  validation {
    condition     = length(var.db_password) >= 20 && length(var.db_password) <= 128 && can(regex("^[A-Za-z0-9_-]+$", var.db_password))
    error_message = "Supply 20-128 random URL-safe characters through a private ephemeral input."
  }
}
variable "db_password_version" {
  type    = number
  default = 1
  validation {
    condition     = var.db_password_version >= 1 && floor(var.db_password_version) == var.db_password_version
    error_message = "Password rotation version must be a positive integer."
  }
}
variable "db_engine_version" {
  description = "Pin a currently offered PostgreSQL 16 minor after RDS availability lookup."
  type        = string
  validation {
    condition     = can(regex("^16\\.[0-9]+$", var.db_engine_version))
    error_message = "Use PostgreSQL 16 with an explicit supported minor."
  }
}
variable "experiment_end_date" {
  description = "UTC date for inventory/cleanup; a tag is not automatic shutdown."
  type        = string
  validation {
    condition     = can(formatdate("YYYY-MM-DD", "${var.experiment_end_date}T00:00:00Z"))
    error_message = "Provide a real YYYY-MM-DD cleanup review date."
  }
}
