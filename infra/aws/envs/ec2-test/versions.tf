terraform {
  required_version = ">= 1.11.0"

  backend "s3" {
    key          = "virtual-room/aws-ec2-test/terraform.tfstate"
    region       = "ap-northeast-2"
    encrypt      = true
    use_lockfile = true
  }

  required_providers {
    aws = { source = "hashicorp/aws", version = "6.73.0" }
  }
}

provider "aws" {
  region              = "ap-northeast-2"
  allowed_account_ids = [var.expected_account_id]

  default_tags {
    tags = { Project = "virtual-room", Environment = "aws-ec2-test", ManagedBy = "terraform" }
  }
}
