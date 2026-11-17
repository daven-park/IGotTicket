locals {
  # Preserve the upstream policy separately; only the reviewed derivative is attached.
  lbc_upstream = jsondecode(file("${path.module}/../../iam/aws-load-balancer-controller-v3.6.3.json"))
  lbc_disabled_actions = toset([
    "elasticloadbalancing:SetWebAcl", "elasticloadbalancing:ModifyCapacityReservation",
    "elasticloadbalancing:ModifyIpPools", "iam:ListServerCertificates", "iam:GetServerCertificate"
  ])
  lbc_policy = {
    Version = "2012-10-17"
    Statement = [for statement in local.lbc_upstream.Statement : merge(statement, {
      Action = [for action in statement.Action : action if !can(regex("^(waf-regional|wafv2|shield|cognito-idp):", action)) && !contains(local.lbc_disabled_actions, action)]
      }, try(length(keys(statement.Condition)), 0) > 0 ? {
      Condition = merge(try(statement.Condition, {}), {
        StringEquals = merge(try(statement.Condition.StringEquals, {}),
          try(statement.Condition.Null["aws:RequestTag/elbv2.k8s.aws/cluster"], "true") == "false" ? {
            "aws:RequestTag/elbv2.k8s.aws/cluster" = local.name
          } : {},
          try(statement.Condition.Null["aws:ResourceTag/elbv2.k8s.aws/cluster"], "true") == "false" ? {
            "aws:ResourceTag/elbv2.k8s.aws/cluster" = local.name
          } : {}
        )
      })
    } : {}) if length([for action in statement.Action : action if !can(regex("^(waf-regional|wafv2|shield|cognito-idp):", action)) && !contains(local.lbc_disabled_actions, action)]) > 0]
  }
  # Replace regional/account wildcards in resource ARNs, retaining Describe/Create
  # resource '*' where the upstream policy requires it. Review this residual scope.
  lbc_scoped_policy = replace(replace(jsonencode(local.lbc_policy),
    "arn:aws:elasticloadbalancing:*:*:", "arn:aws:elasticloadbalancing:ap-northeast-2:${var.expected_account_id}:"),
  "arn:aws:ec2:*:*:", "arn:aws:ec2:ap-northeast-2:${var.expected_account_id}:")
  runtime_parameter_name = "/virtual-room/aws-dev/runtime"
}

resource "aws_iam_policy" "load_balancer" {
  name   = "${local.name}-load-balancer"
  policy = local.lbc_scoped_policy
  lifecycle {
    precondition {
      condition     = filesha256("${path.module}/../../iam/aws-load-balancer-controller-v3.6.3.json") == "16f232c9d9f79366fe949c4550ad517a202380058a9e48d45a4e215044a20a6a"
      error_message = "The reviewed controller IAM source changed; review the new policy before planning."
    }
  }
}
resource "aws_iam_role" "load_balancer" {
  name = "${local.name}-load-balancer"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect = "Allow", Principal = { Service = "pods.eks.amazonaws.com" },
    Action = ["sts:AssumeRole", "sts:TagSession"],
    Condition = { StringEquals = {
      "aws:RequestTag/eks-cluster-arn"            = aws_eks_cluster.dev.arn
      "aws:RequestTag/kubernetes-namespace"       = "kube-system"
      "aws:RequestTag/kubernetes-service-account" = "aws-load-balancer-controller"
    } }
  }] })
}
resource "aws_iam_role_policy_attachment" "load_balancer" {
  role       = aws_iam_role.load_balancer.name
  policy_arn = aws_iam_policy.load_balancer.arn
}
resource "aws_eks_pod_identity_association" "load_balancer" {
  cluster_name    = aws_eks_cluster.dev.name
  namespace       = "kube-system"
  service_account = "aws-load-balancer-controller"
  role_arn        = aws_iam_role.load_balancer.arn
  depends_on      = [aws_eks_addon.pod_identity, aws_iam_role_policy_attachment.load_balancer]
}

# No secret value is created/read through Terraform or persisted in its state.
# This policy is not attached to the application, nodes, or existing IAM users.
resource "aws_iam_policy" "runtime_read" {
  name = "${local.name}-runtime-read"
  policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect   = "Allow", Action = ["ssm:GetParameter"],
    Resource = "arn:aws:ssm:ap-northeast-2:${var.expected_account_id}:parameter${local.runtime_parameter_name}"
  }] })
}
