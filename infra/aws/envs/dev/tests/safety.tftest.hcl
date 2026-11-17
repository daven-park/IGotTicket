mock_provider "aws" {
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::123456789012:role/mock-role" }
  }
  mock_resource "aws_iam_policy" {
    defaults = { arn = "arn:aws:iam::123456789012:policy/mock-policy" }
  }
  mock_resource "aws_eks_cluster" {
    override_during = plan
    defaults        = { arn = "arn:aws:eks:ap-northeast-2:123456789012:cluster/virtual-room-aws-dev" }
  }
  mock_resource "aws_launch_template" {
    defaults = { id = "lt-0123456789abcdef0", latest_version = 1 }
  }
  mock_resource "aws_vpc" {
    defaults = { id = "vpc-0123456789abcdef0" }
  }
  mock_resource "aws_subnet" {
    defaults = { id = "subnet-0123456789abcdef0" }
  }
  mock_resource "aws_security_group" {
    defaults = { id = "sg-0123456789abcdef0" }
  }
}

variables {
  expected_account_id      = "123456789012"
  operator_role_arn        = "arn:aws:iam::123456789012:role/test-operator"
  admin_cidrs              = ["192.0.2.1/32"]
  availability_zones       = ["ap-northeast-2a", "ap-northeast-2c"]
  kubernetes_version       = "1.35"
  node_ami_release_version = "1.35.0-20260101"
  db_engine_version        = "16.10"
  db_password              = "test-only-ephemeral-never-deploy"
  experiment_end_date      = "2026-12-01"
  addon_versions = {
    vpc_cni      = "v1.0.0-eksbuild.1"
    kube_proxy   = "v1.0.0-eksbuild.1"
    coredns      = "v1.0.0-eksbuild.1"
    pod_identity = "v1.0.0-eksbuild.1"
    ebs_csi      = "v1.0.0-eksbuild.1"
  }
}

run "fixed_two_small_nodes_and_private_data" {
  command = plan
  assert {
    condition = length(aws_eks_node_group.small) == 2 && alltrue([
      for node in aws_eks_node_group.small : node.scaling_config[0].desired_size == 1 &&
      node.scaling_config[0].max_size == 1 && length(node.instance_types) == 1 && contains(node.instance_types, "t3.small") &&
      node.update_config[0].update_strategy == "MINIMAL"
    ])
    error_message = "Node count/type/surge drifted beyond the reviewed low-cost boundary."
  }
  assert {
    condition     = !aws_db_instance.postgres.publicly_accessible && !aws_db_instance.postgres.multi_az && aws_db_instance.postgres.storage_encrypted && aws_db_instance.postgres.deletion_protection
    error_message = "RDS must remain private, encrypted, protected, and Single-AZ."
  }
  assert {
    condition     = aws_launch_template.nodes.metadata_options[0].http_tokens == "required" && aws_launch_template.nodes.metadata_options[0].http_put_response_hop_limit == 1 && aws_launch_template.nodes.credit_specification[0].cpu_credits == "standard"
    error_message = "Node credential isolation or CPU cost control changed."
  }
  assert {
    condition     = aws_eks_cluster.dev.upgrade_policy[0].support_type == "STANDARD" && aws_eks_cluster.dev.vpc_config[0].endpoint_private_access
    error_message = "Extended support billing or missing private API access is forbidden."
  }
}
run "reject_broad_public_api" {
  command = plan
  variables { admin_cidrs = ["0.0.0.0/0"] }
  expect_failures = [var.admin_cidrs]
}
run "reject_root_operator" {
  command = plan
  variables { operator_role_arn = "arn:aws:iam::123456789012:root" }
  expect_failures = [var.operator_role_arn]
}
run "reject_single_az" {
  command = plan
  variables { availability_zones = ["ap-northeast-2a", "ap-northeast-2a"] }
  expect_failures = [var.availability_zones]
}

run "application_identity_and_parameter_scope" {
  command = plan
  assert {
    condition     = jsondecode(aws_iam_role.load_balancer.assume_role_policy).Statement[0].Condition.StringEquals["aws:RequestTag/kubernetes-service-account"] == "aws-load-balancer-controller" && jsondecode(aws_iam_role.load_balancer.assume_role_policy).Statement[0].Condition.StringEquals["aws:RequestTag/eks-cluster-arn"] == aws_eks_cluster.dev.arn
    error_message = "Controller identity must be scoped to the reviewed cluster and service account."
  }
  assert {
    condition     = jsondecode(aws_iam_policy.runtime_read.policy).Statement[0].Action == ["ssm:GetParameter"] && jsondecode(aws_iam_policy.runtime_read.policy).Statement[0].Resource == "arn:aws:ssm:ap-northeast-2:123456789012:parameter/virtual-room/aws-dev/runtime"
    error_message = "Runtime reader must allow only one parameter, not recursive paths or writes."
  }
  assert {
    condition = alltrue([for statement in jsondecode(aws_iam_policy.load_balancer.policy).Statement :
      alltrue([for action in statement.Action : !can(regex("^(waf-regional|wafv2|shield|cognito-idp):", action)) && action != "elasticloadbalancing:ModifyCapacityReservation"])
    ])
    error_message = "Disabled optional services must not be present in the controller policy."
  }
  assert {
    condition     = alltrue([for statement in jsondecode(aws_iam_policy.load_balancer.policy).Statement : try(statement.Condition.StringEquals, null) != {}])
    error_message = "Do not generate an empty IAM StringEquals condition."
  }
}
