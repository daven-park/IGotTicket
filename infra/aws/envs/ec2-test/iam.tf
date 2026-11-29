locals {
  parameter_prefix = "/virtual-room/ec2-test"
  parameter_names  = [for name in ["runtime", "tls-chain", "tls-key"] : "${local.parameter_prefix}/${name}"]
  parameter_arns   = [for name in local.parameter_names : "arn:aws:ssm:ap-northeast-2:${var.expected_account_id}:parameter${name}"]
}

resource "aws_iam_role" "host" {
  name = "virtual-room-ec2-test-host"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.host.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "host" {
  name = "virtual-room-ec2-test-host"
  role = aws_iam_role.host.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "ssm:GetParameter", Resource = local.parameter_arns },
      # The SSM core policy also grants parameter reads. Explicitly deny all other paths.
      { Effect = "Deny", Action = "ssm:GetParameter*", NotResource = local.parameter_arns },
      { Effect = "Allow", Action = "ecr:GetAuthorizationToken", Resource = "*" },
      {
        Effect   = "Allow"
        Action   = ["ecr:BatchCheckLayerAvailability", "ecr:GetDownloadUrlForLayer", "ecr:BatchGetImage"]
        Resource = [for service in ["backend", "frontend"] : "arn:aws:ecr:ap-northeast-2:${var.expected_account_id}:repository/${var.repository_prefix}/${service}"]
      }
    ]
  })
}

resource "aws_iam_instance_profile" "host" {
  name = "virtual-room-ec2-test-host"
  role = aws_iam_role.host.name
}
