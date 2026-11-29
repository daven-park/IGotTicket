mock_provider "aws" {}

variables {
  expected_account_id = "111111111111"
  availability_zone   = "ap-northeast-2a"
  ami_id              = "ami-0123456789abcdef0"
  test_hostname       = "tests.example.com"
  client_ipv4_cidrs   = ["8.8.8.8/32"]
  repository_prefix   = "virtual-room-ec2-test"
  postgres_image      = "postgres@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  redis_image         = "redis@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  caddy_image         = "caddy@sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
}

run "private_data_and_narrow_edge" {
  command = plan

  assert {
    condition = (
      aws_instance.test.metadata_options[0].http_tokens == "required" &&
      aws_instance.test.metadata_options[0].http_put_response_hop_limit == 1 &&
      aws_instance.test.associate_public_ip_address == false &&
      aws_instance.test.key_name == null &&
      aws_instance.test.root_block_device[0].encrypted &&
      aws_instance.test.credit_specification[0].cpu_credits == "standard" &&
      aws_ebs_volume.data.encrypted && aws_ebs_volume.data.type == "gp3" &&
      aws_ebs_volume.data.size >= 30 &&
      aws_ebs_volume.data.availability_zone == aws_instance.test.availability_zone
    )
    error_message = "The instance or its data disks violate isolation requirements."
  }

  assert {
    condition = (
      length(aws_security_group.edge.ingress) == 0 &&
      length(aws_vpc_security_group_ingress_rule.client) == 1 &&
      aws_vpc_security_group_ingress_rule.client["8.8.8.8/32"].from_port == 443 &&
      aws_vpc_security_group_ingress_rule.client["8.8.8.8/32"].to_port == 443 &&
      aws_vpc_security_group_ingress_rule.self_probe.from_port == 443 &&
      aws_vpc_security_group_ingress_rule.self_probe.to_port == 443
    )
    error_message = "Only HTTPS from reviewed addresses and the instance EIP is permitted."
  }
}

run "reject_broad_and_live_inputs" {
  command = plan
  variables {
    client_ipv4_cidrs = ["0.0.0.0/0"]
    test_hostname     = "igott.duckdns.org"
    repository_prefix = "ticketing-aws-production"
  }
  expect_failures = [var.client_ipv4_cidrs, var.test_hostname, var.repository_prefix]
}
