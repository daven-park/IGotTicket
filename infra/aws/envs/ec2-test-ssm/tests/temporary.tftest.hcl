mock_provider "aws" {}

variables {
  expected_account_id = "111111111111"
  availability_zone   = "ap-northeast-2b"
  ami_id              = "ami-0123456789abcdef0"
  expires_at          = "2026-12-02T06:19:37Z"
}

run "isolated_temporary_host" {
  command = plan

  assert {
    condition = (
      aws_instance.test.instance_type == "c7i-flex.large" &&
      aws_instance.test.associate_public_ip_address == false &&
      aws_instance.test.metadata_options[0].http_tokens == "required" &&
      aws_instance.test.metadata_options[0].http_put_response_hop_limit == 1 &&
      aws_instance.test.root_block_device[0].encrypted &&
      aws_instance.test.root_block_device[0].volume_type == "gp3" &&
      aws_instance.test.root_block_device[0].volume_size == 20 &&
      aws_ebs_volume.data.encrypted && aws_ebs_volume.data.type == "gp3" &&
      aws_ebs_volume.data.size == 30 && aws_ebs_volume.data.availability_zone == aws_instance.test.availability_zone &&
      aws_instance.test.tags["ExpiresAt"] == var.expires_at &&
      aws_instance.test.tags["Environment"] == "aws-ec2-test-ssm"
    )
    error_message = "The host, storage or ownership tags exceed EC2-SPLIT-02E."
  }

  assert {
    condition = (
      length(aws_security_group.edge.ingress) == 0 &&
      length(aws_security_group.edge.egress) == 1 &&
      one(aws_security_group.edge.egress).from_port == 443 &&
      one(aws_security_group.edge.egress).to_port == 443 &&
      one(aws_security_group.edge.egress).protocol == "tcp"
    )
    error_message = "The host must have no ingress and only HTTPS egress."
  }

  assert {
    condition = (
      toset(jsondecode(aws_iam_role_policy.host.policy).Statement[0].Action) == toset([
        "ssm:UpdateInstanceInformation", "ssmmessages:CreateControlChannel",
        "ssmmessages:CreateDataChannel", "ssmmessages:OpenControlChannel",
        "ssmmessages:OpenDataChannel"
      ]) &&
      length(jsondecode(aws_iam_role_policy.host.policy).Statement) == 1
    )
    error_message = "The host role must only register and open SSM channels."
  }
}

run "reject_unapproved_zone_and_bad_expiration" {
  command = plan
  variables {
    availability_zone = "ap-northeast-2a"
    expires_at        = "never"
  }
  expect_failures = [var.availability_zone, var.expires_at]
}
