resource "aws_iam_role" "pod" {
  for_each = toset(["vpc-cni", "ebs-csi"])
  name     = "${local.name}-${each.value}"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect = "Allow", Principal = { Service = "pods.eks.amazonaws.com" },
    Action = ["sts:AssumeRole", "sts:TagSession"],
    Condition = { StringEquals = {
      "aws:RequestTag/kubernetes-namespace"       = "kube-system"
      "aws:RequestTag/kubernetes-service-account" = each.key == "vpc-cni" ? "aws-node" : "ebs-csi-controller-sa"
    } }
  }] })
}
resource "aws_iam_role_policy_attachment" "pod" {
  for_each = {
    vpc-cni = "arn:aws:iam::aws:policy/AmazonEKS_CNI_Policy"
    ebs-csi = "arn:aws:iam::aws:policy/service-role/AmazonEBSCSIDriverPolicy"
  }
  role       = aws_iam_role.pod[each.key].name
  policy_arn = each.value
}
resource "aws_eks_addon" "vpc_cni" {
  cluster_name  = aws_eks_cluster.dev.name
  addon_name    = "vpc-cni"
  addon_version = var.addon_versions.vpc_cni
  pod_identity_association {
    role_arn        = aws_iam_role.pod["vpc-cni"].arn
    service_account = "aws-node"
  }
  depends_on = [aws_iam_role_policy_attachment.pod, aws_eks_addon.pod_identity]
}
resource "aws_eks_addon" "kube_proxy" {
  cluster_name  = aws_eks_cluster.dev.name
  addon_name    = "kube-proxy"
  addon_version = var.addon_versions.kube_proxy
}
resource "aws_eks_addon" "pod_identity" {
  cluster_name  = aws_eks_cluster.dev.name
  addon_name    = "eks-pod-identity-agent"
  addon_version = var.addon_versions.pod_identity
}
resource "aws_eks_addon" "coredns" {
  cluster_name  = aws_eks_cluster.dev.name
  addon_name    = "coredns"
  addon_version = var.addon_versions.coredns
  depends_on    = [aws_eks_node_group.small]
}
resource "aws_eks_addon" "ebs_csi" {
  cluster_name  = aws_eks_cluster.dev.name
  addon_name    = "aws-ebs-csi-driver"
  addon_version = var.addon_versions.ebs_csi
  pod_identity_association {
    role_arn        = aws_iam_role.pod["ebs-csi"].arn
    service_account = "ebs-csi-controller-sa"
  }
  depends_on = [aws_eks_addon.pod_identity, aws_iam_role_policy_attachment.pod]
}
