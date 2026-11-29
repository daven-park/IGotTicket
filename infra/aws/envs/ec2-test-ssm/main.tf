terraform {
  required_version = ">= 1.11.0"
  backend "s3" {
    key          = "virtual-room/aws-ec2-test-ssm/terraform.tfstate"
    region       = "ap-northeast-2"
    encrypt      = true
    use_lockfile = true
  }
  required_providers {
    aws = { source = "hashicorp/aws", version = "6.73.0" }
  }
}

variable "expected_account_id" {
  type = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_account_id))
    error_message = "Supply the approved AWS account ID."
  }
}
variable "availability_zone" {
  type = string
  validation {
    condition     = contains(["ap-northeast-2b", "ap-northeast-2d"], var.availability_zone)
    error_message = "Use one of the reviewed Seoul zones."
  }
}
variable "ami_id" {
  type = string
  validation {
    condition     = can(regex("^ami-[0-9a-f]{17}$", var.ami_id))
    error_message = "Supply the reviewed standard AL2023 x86_64 AMI."
  }
}
variable "expires_at" {
  type = string
  validation {
    condition     = endswith(var.expires_at, "Z") && can(formatdate("YYYY", var.expires_at))
    error_message = "Supply a UTC RFC 3339 expiry timestamp."
  }
}

locals {
  name   = "virtual-room-ec2-test-ssm"
  tags   = { Name = local.name, Project = "virtual-room", Environment = "aws-ec2-test-ssm", ExpiresAt = var.expires_at, ManagedBy = "terraform" }
  source = "/usr/local/lib/virtual-room-test"
  device = "/dev/disk/by-id/nvme-Amazon_Elastic_Block_Store_${replace(aws_ebs_volume.data.id, "-", "")}"
  shared = "${path.module}/../ec2-test/files"
}

provider "aws" {
  region              = "ap-northeast-2"
  allowed_account_ids = [var.expected_account_id]
  default_tags { tags = local.tags }
}

resource "aws_vpc" "test" {
  cidr_block           = "10.253.3.0/24"
  enable_dns_support   = true
  enable_dns_hostnames = true
}

resource "aws_subnet" "test" {
  vpc_id                  = aws_vpc.test.id
  cidr_block              = aws_vpc.test.cidr_block
  availability_zone       = var.availability_zone
  map_public_ip_on_launch = false
}

resource "aws_internet_gateway" "test" {
  vpc_id = aws_vpc.test.id
}

resource "aws_route_table" "test" {
  vpc_id = aws_vpc.test.id
}

resource "aws_route" "internet" {
  route_table_id         = aws_route_table.test.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.test.id
}

resource "aws_route_table_association" "test" {
  subnet_id      = aws_subnet.test.id
  route_table_id = aws_route_table.test.id
}

resource "aws_security_group" "edge" {
  name    = local.name
  vpc_id  = aws_vpc.test.id
  ingress = []
  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_eip" "test" {
  domain = "vpc"
}

resource "aws_eip_association" "test" {
  allocation_id = aws_eip.test.id
  instance_id   = aws_instance.test.id
  depends_on    = [aws_route.internet, aws_route_table_association.test]
}

resource "aws_iam_role" "host" {
  name = local.name
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy" "host" {
  name = local.name
  role = aws_iam_role.host.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = ["ssm:UpdateInstanceInformation", "ssmmessages:CreateControlChannel", "ssmmessages:CreateDataChannel",
      "ssmmessages:OpenControlChannel", "ssmmessages:OpenDataChannel"]
      Resource = "*"
    }]
  })
}

resource "aws_iam_instance_profile" "host" {
  name = local.name
  role = aws_iam_role.host.name
}

resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  type              = "gp3"
  size              = 30
  encrypted         = true
  lifecycle { prevent_destroy = true }
}

resource "aws_volume_attachment" "data" {
  instance_id = aws_instance.test.id
  volume_id   = aws_ebs_volume.data.id
  device_name = "/dev/sdf"
}

resource "aws_instance" "test" {
  ami                         = var.ami_id
  instance_type               = "c7i-flex.large"
  availability_zone           = var.availability_zone
  subnet_id                   = aws_subnet.test.id
  vpc_security_group_ids      = [aws_security_group.edge.id]
  associate_public_ip_address = false
  iam_instance_profile        = aws_iam_instance_profile.host.name
  user_data_replace_on_change = true
  tags                        = local.tags
  volume_tags                 = local.tags
  depends_on                  = [aws_iam_role_policy.host]

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  root_block_device {
    volume_type           = "gp3"
    volume_size           = 20
    encrypted             = true
    delete_on_termination = true
  }
  user_data_base64 = base64gzip("#cloud-config\n${yamlencode({
    ssh_pwauth = false
    write_files = concat(
      [for name in ["compose.yml", "start-data.sh", "install-tools.sh"] : {
        path = "${local.source}/${name}", permissions = "0600", content = file("${path.module}/files/${name}")
      }],
      [
        { path = "${local.source}/test-host.py", permissions = "0600", content = file("${local.shared}/test-host.py") },
        { path = "${local.source}/host.json", permissions = "0600", content = jsonencode({ device = local.device }) }
      ],
      [for name in ["virtual-room-test-disk.service", "opt-virtual_room.mount", "docker.service.d/virtual-room-test.conf"] : {
        path = "/etc/systemd/system/${name}", permissions = "0644", content = replace(file("${local.shared}/${name}"), "DATA_DEVICE", local.device)
      }],
      [{ path = "/etc/systemd/system/virtual-room-test-data.service", permissions = "0644", content = file("${path.module}/files/virtual-room-test-data.service") }]
    )
    runcmd = [["bash", "${local.source}/install-tools.sh"]]
  })}")
}

output "test_target" {
  value = {
    instance = aws_instance.test.id
    eip      = aws_eip.test.id
    volume   = aws_ebs_volume.data.id
    vpc      = aws_vpc.test.id
    subnet   = aws_subnet.test.id
    sg       = aws_security_group.edge.id
    gateway  = aws_internet_gateway.test.id
    route    = aws_route_table.test.id
    host_iam = aws_iam_role.host.name
  }
}
